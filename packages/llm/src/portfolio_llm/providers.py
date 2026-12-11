"""Providers: the LiteLLM gateway (only live path), replay, recording and a test stub."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

import httpx
from portfolio_core.ids import new_id

from portfolio_llm.types import (
    ChatRequest,
    ChatResponse,
    GatewayRefused,
    GatewayUnavailable,
    ReplayMiss,
    Usage,
)


class Provider(Protocol):
    """Anything that can answer a :class:`ChatRequest`."""

    def complete(self, request: ChatRequest) -> ChatResponse:
        """Return the model's response or raise an :class:`~portfolio_llm.types.LLMError`."""
        ...


class CircuitBreaker:
    """Opens after ``threshold`` consecutive failures and stays open for ``cooldown`` seconds."""

    def __init__(
        self,
        threshold: int = 5,
        cooldown: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.threshold, self.cooldown, self._clock = threshold, cooldown, clock
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        """True while calls should be refused without trying."""
        if self._opened_at is None:
            return False
        if self._clock() - self._opened_at >= self.cooldown:
            self._opened_at = None  # half-open: allow one trial call
            self._failures = self.threshold - 1
            return False
        return True

    def success(self) -> None:
        """Record a successful call."""
        self._failures, self._opened_at = 0, None

    def failure(self) -> None:
        """Record a failed call; open the circuit at the threshold."""
        self._failures += 1
        if self._failures >= self.threshold:
            self._opened_at = self._clock()


_RETRY_STATUS = {429, 500, 502, 503, 504}


class GatewayProvider:
    """Calls the LiteLLM OpenAI-compatible ``/chat/completions`` endpoint with a use-case key.

    Retries 429/5xx and transport errors with exponential backoff; a 429 caused by an exhausted
    budget is a refusal, not a retry. Provider keys never appear here: only the gateway
    virtual key for the use case.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff: float = 0.5,
        breaker: CircuitBreaker | None = None,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key:
            raise GatewayRefused("no gateway key configured for this use case")
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._key = api_key
        self._max_retries, self._backoff, self._sleep = max_retries, backoff, sleep
        self._breaker = breaker or CircuitBreaker()
        self._http = http or httpx.Client(timeout=timeout)

    def _body(self, request: ChatRequest) -> dict[str, object]:
        body: dict[str, object] = {
            "model": request.model,
            "messages": [m.model_dump() for m in request.messages],
            "temperature": request.temperature,
            "metadata": {
                "use_case_id": request.use_case_id,
                "prompt_version": request.prompt_version,
                "trace_id": request.trace_id,
                "tags": [request.use_case_id, request.prompt_version],
            },
        }
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        if request.json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name or "output",
                    "schema": request.json_schema,
                    "strict": True,
                },
            }
        return body

    def complete(self, request: ChatRequest) -> ChatResponse:
        """Send the request, retrying transient failures."""
        if self._breaker.is_open:
            raise GatewayUnavailable("circuit open after repeated gateway failures")
        idempotency_key = new_id()
        headers = {"Authorization": f"Bearer {self._key}", "Idempotency-Key": idempotency_key}
        last_error = "no attempt made"
        for attempt in range(self._max_retries + 1):
            if attempt:
                self._sleep(self._backoff * 2 ** (attempt - 1))
            try:
                r = self._http.post(self._url, json=self._body(request), headers=headers)
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                continue
            if r.status_code == 200:
                self._breaker.success()
                return self._parse(r)
            text = r.text[:500]
            if r.status_code in (401, 403) or "budget" in text.lower():
                self._breaker.success()  # the gateway is healthy; it said no
                raise GatewayRefused(f"gateway refused ({r.status_code}): {text}")
            if r.status_code not in _RETRY_STATUS:
                self._breaker.success()
                raise GatewayRefused(f"gateway rejected request ({r.status_code}): {text}")
            last_error = f"HTTP {r.status_code}: {text}"
        self._breaker.failure()
        raise GatewayUnavailable(f"gateway unavailable after retries: {last_error}")

    @staticmethod
    def _parse(r: httpx.Response) -> ChatResponse:
        data = r.json()
        usage = data.get("usage") or {}
        cost_header = r.headers.get("x-litellm-response-cost")
        return ChatResponse(
            content=data["choices"][0]["message"]["content"] or "",
            model=data.get("model", ""),
            usage=Usage(
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                cost=float(cost_header) if cost_header else None,
            ),
            source="gateway",
            request_id=data.get("id"),
        )


class ReplayProvider:
    """Answers from recorded responses in ``directory/<replay_key>.json``. Never calls out."""

    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def complete(self, request: ChatRequest) -> ChatResponse:
        """Return the recorded response or raise :class:`ReplayMiss`."""
        path = self._dir / f"{request.replay_key()}.json"
        if not path.is_file():
            raise ReplayMiss(
                f"no recording for {request.use_case_id}/{request.prompt_version} "
                f"({path.name}); record it in live mode first"
            )
        response = ChatResponse.model_validate_json(path.read_text(encoding="utf-8"))
        return response.model_copy(update={"source": "replay"})


class RecordingProvider:
    """Wraps a live provider and saves every response for later replay."""

    def __init__(self, inner: Provider, directory: Path) -> None:
        self._inner, self._dir = inner, directory

    def complete(self, request: ChatRequest) -> ChatResponse:
        """Call the inner provider and write the response to the replay directory."""
        response = self._inner.complete(request)
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / f"{request.replay_key()}.json"
        path.write_text(json.dumps(response.model_dump(mode="json"), indent=2), encoding="utf-8")
        return response


class StubProvider:
    """Returns scripted answers in order (or from a function). For tests only."""

    def __init__(self, answers: Sequence[str] | Callable[[ChatRequest], str]) -> None:
        self._answers = answers
        self.requests: list[ChatRequest] = []

    def complete(self, request: ChatRequest) -> ChatResponse:
        """Return the next scripted answer."""
        self.requests.append(request)
        if callable(self._answers):
            content = self._answers(request)
        else:
            content = self._answers[min(len(self.requests), len(self._answers)) - 1]
        return ChatResponse(content=content, model=request.model, source="stub")
