"""Tables for per-product role assignments and API tokens (added to each app's metadata)."""

from __future__ import annotations

from sqlalchemy import Column, DateTime, MetaData, String, Table, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB


def role_assignment_table(metadata: MetaData) -> Table:
    """``role_assignment(user_id, product, role)``; ``product='*'`` means every product."""
    if "role_assignment" in metadata.tables:
        return metadata.tables["role_assignment"]
    return Table(
        "role_assignment",
        metadata,
        Column("user_id", String(128), primary_key=True),
        Column("product", String(32), primary_key=True),
        Column("role", String(16), nullable=False),
        Column("granted_by", String(128), nullable=True),
        Column("granted_at", DateTime(timezone=True), server_default=func.now()),
    )


def api_token_table(metadata: MetaData) -> Table:
    """``api_token``: only the argon2 hash of the secret is stored."""
    if "api_token" in metadata.tables:
        return metadata.tables["api_token"]
    return Table(
        "api_token",
        metadata,
        Column("id", String(26), primary_key=True),
        Column("user_id", String(128), nullable=False),
        Column("name", String(128), nullable=False),
        Column("secret_hash", String(256), nullable=False),
        Column("scopes", JSONB, nullable=False),
        Column("roles", JSONB, nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("revoked_at", DateTime(timezone=True), nullable=True),
        UniqueConstraint("user_id", "name", name="uq_api_token_user_name"),
    )
