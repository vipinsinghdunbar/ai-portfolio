"""F0-5: gateway client, structured output with repairs, replay determinism, failure handling."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from portfolio_llm import (
    ChatRequest,
    CircuitBreaker,
    GatewayProvider,
    GatewayRefused,
    GatewayUnavailable,
    LLMClient,
    Message,
    RecordingProvider,
    ReplayMiss,
    ReplayProvider,
    SchemaViolation,
    StubProvider,
    client_from_env,
)
from pydantic import BaseModel

MSGS = [Message(role="user", content="map column Amount")]


class Mapping(BaseModel):
    target: str
    confidence: float


def ok_body(content: str) -> dict[str, object]:
    return {
        "id": "chatcmpl-1",
        "model": "reasoning-primary",
        "choices": [{"message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }


def gateway(handler: object, **kw: object) -> GatewayProvider:
    http = httpx.Client(transport=httpx.MockTransport(handler))  # type: ignore[arg-type]
    return GatewayProvider("http://gw:4000/", "sk-use-case", http=http, sleep=lambda _: None, **kw)  # type: ignore[arg-type]


def test_structured_output_valid_first_time() -> None:
    stub = StubProvider(['{"target": "BT-112", "confidence": 0.9}'])
    result = LLMClient(stub, "p1-mapping").structured(
        MSGS, Mapping, model="reasoning-primary", prompt_version="draft_mapping@v1"
    )
    assert result.value == Mapping(target="BT-112", confidence=0.9)
    assert result.repairs == 0
    req = stub.requests[0]
    assert req.json_schema == Mapping.model_json_schema()
    assert req.use_case_id == "p1-mapping"


def test_structured_output_repairs_then_succeeds() -> None:
    stub = StubProvider(
        ["not json", '{"target": "BT-112"}', '{"target": "BT-112", "confidence": 1}']
    )
    result = LLMClient(stub, "p1-mapping").structured(MSGS, Mapping, model="m", prompt_version="v1")
    assert result.repairs == 2
    assert len(result.responses) == 3
    last = stub.requests[-1].messages
    assert last[-1].role == "user"
    assert "not valid" in last[-1].content
    assert last[-2].role == "assistant"


def test_structured_output_gives_up_after_repair_budget() -> None:
    stub = StubProvider(["{}"])
    with pytest.raises(SchemaViolation, match="after 2 repairs"):
        LLMClient(stub, "p1-mapping").structured(MSGS, Mapping, model="m", prompt_version="v1")
    assert len(stub.requests) == 3


def test_chat_and_callable_stub() -> None:
    stub = StubProvider(lambda r: r.messages[-1].content.upper())
    assert LLMClient(stub, "u").chat(MSGS, model="m", prompt_version="v1").content.startswith("MAP")


def test_gateway_sends_key_metadata_schema_and_parses_cost() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["idem"] = request.headers["idempotency-key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json=ok_body('{"target":"x","confidence":0.5}'),
            headers={"x-litellm-response-cost": "0.0021"},
        )

    client = LLMClient(gateway(handler), "p1-mapping")
    result = client.structured(
        MSGS, Mapping, model="reasoning-primary", prompt_version="v3", trace_id="t-1"
    )
    body = seen["body"]
    assert isinstance(body, dict)
    assert seen["url"] == "http://gw:4000/chat/completions"
    assert seen["auth"] == "Bearer sk-use-case"
    assert body["metadata"]["use_case_id"] == "p1-mapping"
    assert body["metadata"]["trace_id"] == "t-1"
    assert body["response_format"]["json_schema"]["name"] == "Mapping"
    usage = result.responses[0].usage
    assert (usage.prompt_tokens, usage.completion_tokens, usage.cost) == (10, 5, 0.0021)


def test_gateway_includes_max_tokens_and_handles_missing_cost() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["max_tokens"] == 50
        return httpx.Response(200, json=ok_body("hi"))

    resp = gateway(handler).complete(
        ChatRequest(model="m", messages=MSGS, use_case_id="u", prompt_version="v", max_tokens=50)
    )
    assert resp.usage.cost is None
    assert "response_format" not in resp.model_dump()


def test_gateway_retries_transient_errors_with_backoff() -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectError("refused")
        if len(calls) == 2:
            return httpx.Response(503, text="upstream down")
        return httpx.Response(200, json=ok_body("ok"))

    http = httpx.Client(transport=httpx.MockTransport(handler))
    gp = GatewayProvider("http://gw", "k", http=http, sleep=sleeps.append, backoff=0.5)
    assert (
        gp.complete(
            ChatRequest(model="m", messages=MSGS, use_case_id="u", prompt_version="v")
        ).content
        == "ok"
    )
    assert sleeps == [0.5, 1.0]


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (401, "Authentication Error"),
        (403, "key_model_access_denied"),
        (422, "Budget has been exceeded"),
        (429, "budget exceeded"),
        (400, "bad request"),
    ],
)
def test_gateway_refusals_are_not_retried(status: int, text: str) -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(status, text=text)

    with pytest.raises(GatewayRefused):
        gateway(handler).complete(
            ChatRequest(model="m", messages=MSGS, use_case_id="u", prompt_version="v")
        )
    assert len(calls) == 1


def test_gateway_unavailable_after_retries_and_circuit_opens() -> None:
    now = [0.0]
    breaker = CircuitBreaker(threshold=2, cooldown=10, clock=lambda: now[0])
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(500, text="boom")

    gp = gateway(handler, breaker=breaker, max_retries=1)
    req = ChatRequest(model="m", messages=MSGS, use_case_id="u", prompt_version="v")
    for _ in range(2):
        with pytest.raises(GatewayUnavailable, match="after retries"):
            gp.complete(req)
    assert len(calls) == 4
    with pytest.raises(GatewayUnavailable, match="circuit open"):
        gp.complete(req)
    assert len(calls) == 4  # refused without calling
    now[0] = 11  # cooldown over: half-open allows one trial, which fails and re-opens
    with pytest.raises(GatewayUnavailable, match="after retries"):
        gp.complete(req)
    assert breaker.is_open


def test_circuit_closes_after_success() -> None:
    b = CircuitBreaker(threshold=1, cooldown=0, clock=lambda: 0.0)
    b.failure()
    assert not b.is_open  # zero cooldown: immediately half-open
    b.success()
    assert not b.is_open


def test_gateway_without_key_fails_closed() -> None:
    with pytest.raises(GatewayRefused, match="no gateway key"):
        GatewayProvider("http://gw", "")


def test_record_then_replay_is_deterministic(tmp_path: Path) -> None:
    live = StubProvider(['{"target": "BT-1", "confidence": 0.7}'])
    recorder = LLMClient(RecordingProvider(live, tmp_path), "p1-mapping")
    first = recorder.structured(MSGS, Mapping, model="m", prompt_version="v1")
    replay = LLMClient(ReplayProvider(tmp_path), "p1-mapping")
    for _ in range(3):
        again = replay.structured(MSGS, Mapping, model="m", prompt_version="v1")
        assert again.value == first.value
        assert again.responses[0].source == "replay"


def test_replay_miss_on_changed_prompt_version(tmp_path: Path) -> None:
    LLMClient(RecordingProvider(StubProvider(["x"]), tmp_path), "u").chat(
        MSGS, model="m", prompt_version="v1"
    )
    with pytest.raises(ReplayMiss, match="v2"):
        LLMClient(ReplayProvider(tmp_path), "u").chat(MSGS, model="m", prompt_version="v2")


def test_replay_key_ignores_trace_id() -> None:
    a = ChatRequest(model="m", messages=MSGS, use_case_id="u", prompt_version="v", trace_id="1")
    b = a.model_copy(update={"trace_id": "2"})
    c = a.model_copy(update={"prompt_version": "w"})
    assert a.replay_key() == b.replay_key() != c.replay_key()


def test_client_from_env_replay_by_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DEMO_MODE", raising=False)
    client = client_from_env(
        "p1-mapping", key_env="LLM_KEY_P1_MAPPING", replay_root=tmp_path, product="onboarding"
    )
    assert isinstance(client.provider, ReplayProvider)


def test_client_from_env_live_needs_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_MODE", "live")
    monkeypatch.delenv("LLM_KEY_P1_MAPPING", raising=False)
    with pytest.raises(GatewayRefused):
        client_from_env("p1-mapping", key_env="LLM_KEY_P1_MAPPING")
    monkeypatch.setenv("LLM_KEY_P1_MAPPING", "sk-virtual")
    assert isinstance(
        client_from_env("p1-mapping", key_env="LLM_KEY_P1_MAPPING").provider, GatewayProvider
    )
