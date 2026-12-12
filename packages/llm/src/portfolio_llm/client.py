"""The LLM client products use: structured output with validation and repair retries."""

from __future__ import annotations

import json
import os
from pathlib import Path

from portfolio_core.logging import get_logger
from portfolio_core.settings import DemoMode
from pydantic import BaseModel, ValidationError

from portfolio_llm.providers import GatewayProvider, Provider, ReplayProvider
from portfolio_llm.types import ChatRequest, ChatResponse, Message, SchemaViolation

REPAIR_INSTRUCTION = (
    "Your previous answer was not valid for the required JSON schema. Errors: {errors}. "
    "Answer again with only a JSON object that satisfies the schema."
)


class StructuredResult[T: BaseModel](BaseModel):
    """Validated output plus the raw responses, for cost accounting and audit."""

    value: T
    responses: list[ChatResponse]
    repairs: int


class LLMClient:
    """Calls one provider for one use case. All product LLM traffic goes through this class."""

    def __init__(self, provider: Provider, use_case_id: str, *, max_repairs: int = 2) -> None:
        self.provider, self.use_case_id, self.max_repairs = provider, use_case_id, max_repairs

    def chat(
        self,
        messages: list[Message],
        *,
        model: str,
        prompt_version: str,
        trace_id: str | None = None,
    ) -> ChatResponse:
        """Plain text completion."""
        return self.provider.complete(
            ChatRequest(
                model=model,
                messages=messages,
                use_case_id=self.use_case_id,
                prompt_version=prompt_version,
                trace_id=trace_id,
            )
        )

    def structured[T: BaseModel](
        self,
        messages: list[Message],
        schema: type[T],
        *,
        model: str,
        prompt_version: str,
        trace_id: str | None = None,
    ) -> StructuredResult[T]:
        """Ask for JSON matching ``schema``, validate it, and repair up to ``max_repairs`` times."""
        json_schema = schema.model_json_schema()
        convo = list(messages)
        responses: list[ChatResponse] = []
        errors = ""
        for attempt in range(self.max_repairs + 1):
            request = ChatRequest(
                model=model,
                messages=convo,
                use_case_id=self.use_case_id,
                prompt_version=prompt_version,
                json_schema=json_schema,
                schema_name=schema.__name__,
                trace_id=trace_id,
            )
            response = self.provider.complete(request)
            responses.append(response)
            try:
                value = schema.model_validate(json.loads(response.content))
            except (json.JSONDecodeError, ValidationError) as exc:
                errors = str(exc)[:1000]
                get_logger("llm").warning(
                    "llm_schema_invalid",
                    use_case_id=self.use_case_id,
                    attempt=attempt,
                    prompt_version=prompt_version,
                )
                convo = [
                    *convo,
                    Message(role="assistant", content=response.content),
                    Message(role="user", content=REPAIR_INSTRUCTION.format(errors=errors)),
                ]
                continue
            return StructuredResult[T](value=value, responses=responses, repairs=attempt)
        raise SchemaViolation(
            f"no valid {schema.__name__} after {self.max_repairs} repairs: {errors}"
        )


def client_from_env(
    use_case_id: str,
    *,
    key_env: str,
    replay_root: Path = Path("data/replays"),
    product: str | None = None,
) -> LLMClient:
    """Build a client from the environment.

    ``DEMO_MODE=replay`` (the default) uses recorded responses under
    ``replay_root/<product>/``; ``DEMO_MODE=live`` calls the gateway at ``LITELLM_URL`` with
    the virtual key in ``key_env``. Live mode without a key fails closed.
    """
    mode = DemoMode(os.environ.get("DEMO_MODE", DemoMode.REPLAY.value))
    if mode is DemoMode.REPLAY:
        return LLMClient(ReplayProvider(replay_root / (product or use_case_id)), use_case_id)
    url = os.environ.get("LITELLM_URL", "http://litellm:4000")
    return LLMClient(GatewayProvider(url, os.environ.get(key_env, "")), use_case_id)
