"""Request/response types and errors for LLM calls."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from portfolio_core.errors import DomainError
from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]


class Message(BaseModel):
    """One chat message."""

    role: Role
    content: str


class ChatRequest(BaseModel):
    """A gateway call. ``model`` is a gateway alias (``reasoning-primary``), not a vendor ID."""

    model: str
    messages: list[Message]
    use_case_id: str
    prompt_version: str
    json_schema: dict[str, Any] | None = None
    schema_name: str | None = None
    temperature: float = 0.0
    max_tokens: int | None = None
    trace_id: str | None = None

    def replay_key(self) -> str:
        """Stable hash of everything that determines the answer (not trace or retry data)."""
        payload = {
            "model": self.model,
            "messages": [m.model_dump() for m in self.messages],
            "use_case_id": self.use_case_id,
            "prompt_version": self.prompt_version,
            "json_schema": self.json_schema,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()


class Usage(BaseModel):
    """Token counts and cost as reported by the gateway (cost may be unknown)."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float | None = None


class ChatResponse(BaseModel):
    """The model's text plus accounting data."""

    content: str
    model: str
    usage: Usage = Field(default_factory=Usage)
    source: Literal["gateway", "replay", "stub"] = "gateway"
    request_id: str | None = None


class LLMError(DomainError):
    """Base class for LLM call failures."""

    status = 502
    code = "llm-error"
    title = "LLM call failed"


class GatewayUnavailable(LLMError):  # noqa: N818 - matches the job state "waiting_retry"
    """Gateway or provider unavailable after retries, or circuit open. Jobs should retry later."""

    status = 503
    code = "llm-gateway-unavailable"
    title = "LLM gateway unavailable"


class GatewayRefused(LLMError):  # noqa: N818
    """The gateway refused the call (missing key, model not allowed, budget exhausted)."""

    status = 403
    code = "llm-gateway-refused"
    title = "LLM call refused by gateway"


class ReplayMiss(LLMError):  # noqa: N818
    """No recorded response for this request in replay mode."""

    status = 409
    code = "llm-replay-miss"
    title = "No recorded response"


class SchemaViolation(LLMError):  # noqa: N818
    """The model did not return valid structured output within the repair budget."""

    status = 422
    code = "llm-schema-violation"
    title = "Structured output invalid"
