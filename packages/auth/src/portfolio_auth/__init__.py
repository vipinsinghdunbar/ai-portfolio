"""Authentication and authorisation shared by all products.

GitHub sign-in with signed session cookies for people, argon2-hashed scoped tokens for CLI/CI,
ordered per-product roles, and a replay-mode guard for the public demo.
"""

from portfolio_auth.assignments import RoleStore, SqlRoleStore, StaticRoleStore
from portfolio_auth.fastapi import (
    AuthContext,
    ReplayModeMiddleware,
    Unauthenticated,
    current_principal,
    require_role,
    resolve_principal,
)
from portfolio_auth.roles import ALL_PRODUCTS, ANONYMOUS_DEMO, Principal, Role
from portfolio_auth.schema import api_token_table, role_assignment_table
from portfolio_auth.tokens import InMemoryTokenStore, SqlTokenStore, TokenRecord, TokenService

__version__ = "0.0.0"

__all__ = [
    "ALL_PRODUCTS",
    "ANONYMOUS_DEMO",
    "AuthContext",
    "InMemoryTokenStore",
    "Principal",
    "ReplayModeMiddleware",
    "Role",
    "RoleStore",
    "SqlRoleStore",
    "SqlTokenStore",
    "StaticRoleStore",
    "TokenRecord",
    "TokenService",
    "Unauthenticated",
    "api_token_table",
    "current_principal",
    "require_role",
    "resolve_principal",
    "role_assignment_table",
]
