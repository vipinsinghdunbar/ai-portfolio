"""Gateway-only LLM client. The only allowed way for portfolio code to call an LLM.

Live calls go to the LiteLLM gateway with a per-use-case virtual key; replay mode answers from
recorded responses; provider SDKs are never imported (a pre-commit hook checks this).
"""

from portfolio_llm.client import LLMClient, StructuredResult, client_from_env
from portfolio_llm.providers import (
    CircuitBreaker,
    GatewayProvider,
    Provider,
    RecordingProvider,
    ReplayProvider,
    StubProvider,
)
from portfolio_llm.types import (
    ChatRequest,
    ChatResponse,
    GatewayRefused,
    GatewayUnavailable,
    LLMError,
    Message,
    ReplayMiss,
    SchemaViolation,
    Usage,
)

__version__ = "0.0.0"

__all__ = [
    "ChatRequest",
    "ChatResponse",
    "CircuitBreaker",
    "GatewayProvider",
    "GatewayRefused",
    "GatewayUnavailable",
    "LLMClient",
    "LLMError",
    "Message",
    "Provider",
    "RecordingProvider",
    "ReplayMiss",
    "ReplayProvider",
    "SchemaViolation",
    "StructuredResult",
    "StubProvider",
    "Usage",
    "client_from_env",
]
