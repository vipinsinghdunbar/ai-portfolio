"""Scoped API tokens for CLI and CI. The secret is shown once and stored as an argon2 hash.

Token format: ``pft_<26-char id>_<secret>``. The id selects the row; the secret is verified
against its hash, so a database leak does not reveal usable tokens.
"""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Protocol

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from portfolio_core.ids import is_valid_id, new_id
from portfolio_core.timeutil import utcnow
from pydantic import BaseModel
from sqlalchemy import Engine, Table, insert, select, update

from portfolio_auth.roles import Principal, Role

PREFIX = "pft_"
_hasher = PasswordHasher()


class TokenRecord(BaseModel):
    """Stored token metadata (never the secret)."""

    id: str
    user_id: str
    name: str
    secret_hash: str
    scopes: list[str]
    roles: dict[str, str]
    created_at: datetime
    revoked_at: datetime | None = None


class TokenStore(Protocol):
    """Persistence for tokens."""

    def add(self, record: TokenRecord) -> None:
        """Store a new token record."""
        ...

    def get(self, token_id: str) -> TokenRecord | None:
        """Return the record or None."""
        ...

    def list_for(self, user_id: str) -> list[TokenRecord]:
        """All tokens of a user, newest first."""
        ...

    def revoke(self, token_id: str, user_id: str) -> bool:
        """Mark revoked; False if not found or not owned by ``user_id``."""
        ...


class InMemoryTokenStore:
    """Token store for tests and single-process demos."""

    def __init__(self) -> None:
        self._rows: dict[str, TokenRecord] = {}

    def add(self, record: TokenRecord) -> None:
        """Store a new token record."""
        self._rows[record.id] = record

    def get(self, token_id: str) -> TokenRecord | None:
        """Return the record or None."""
        return self._rows.get(token_id)

    def list_for(self, user_id: str) -> list[TokenRecord]:
        """All tokens of a user, newest first."""
        rows = [r for r in self._rows.values() if r.user_id == user_id]
        return sorted(rows, key=lambda r: r.id, reverse=True)

    def revoke(self, token_id: str, user_id: str) -> bool:
        """Mark revoked; False if not found or not owned by ``user_id``."""
        row = self._rows.get(token_id)
        if row is None or row.user_id != user_id or row.revoked_at:
            return False
        self._rows[token_id] = row.model_copy(update={"revoked_at": utcnow()})
        return True


class SqlTokenStore:
    """Token store backed by the ``api_token`` table."""

    def __init__(self, engine: Engine, table: Table) -> None:
        self._engine, self._t = engine, table

    def add(self, record: TokenRecord) -> None:
        """Store a new token record."""
        with self._engine.begin() as c:
            c.execute(insert(self._t).values(**record.model_dump()))

    def get(self, token_id: str) -> TokenRecord | None:
        """Return the record or None."""
        with self._engine.connect() as c:
            row = c.execute(select(self._t).where(self._t.c.id == token_id)).mappings().first()
        return TokenRecord.model_validate(dict(row)) if row else None

    def list_for(self, user_id: str) -> list[TokenRecord]:
        """All tokens of a user, newest first."""
        q = select(self._t).where(self._t.c.user_id == user_id).order_by(self._t.c.id.desc())
        with self._engine.connect() as c:
            return [TokenRecord.model_validate(dict(r)) for r in c.execute(q).mappings()]

    def revoke(self, token_id: str, user_id: str) -> bool:
        """Mark revoked; False if not found or not owned by ``user_id``."""
        q = (
            update(self._t)
            .where(
                self._t.c.id == token_id,
                self._t.c.user_id == user_id,
                self._t.c.revoked_at.is_(None),
            )
            .values(revoked_at=utcnow())
        )
        with self._engine.begin() as c:
            return c.execute(q).rowcount == 1


class TokenService:
    """Create, verify, list and revoke API tokens."""

    def __init__(self, store: TokenStore) -> None:
        self.store = store

    def create(
        self, user_id: str, name: str, roles: dict[str, Role], scopes: list[str]
    ) -> tuple[str, TokenRecord]:
        """Return ``(plaintext_token, record)``. The plaintext is not stored anywhere."""
        token_id, secret = new_id(), secrets.token_urlsafe(32)
        record = TokenRecord(
            id=token_id,
            user_id=user_id,
            name=name,
            secret_hash=_hasher.hash(secret),
            scopes=sorted(scopes),
            roles={p: r.name.lower() for p, r in roles.items()},
            created_at=utcnow(),
        )
        self.store.add(record)
        return f"{PREFIX}{token_id}_{secret}", record

    def verify(self, token: str) -> Principal | None:
        """Return the token's principal, or None if malformed, unknown, wrong or revoked."""
        if not token.startswith(PREFIX):
            return None
        token_id, sep, secret = token[len(PREFIX) :].partition("_")
        if not sep or not is_valid_id(token_id) or not secret:
            return None
        record = self.store.get(token_id)
        if record is None or record.revoked_at is not None:
            return None
        try:
            _hasher.verify(record.secret_hash, secret)
        except (VerificationError, InvalidHashError):
            return None
        return Principal(
            subject=record.user_id,
            kind="token",
            roles={p: Role.parse(r) for p, r in record.roles.items()},
            scopes=frozenset(record.scopes),
        )

    def revoke(self, token_id: str, user_id: str) -> bool:
        """Revoke one of ``user_id``'s tokens."""
        return self.store.revoke(token_id, user_id)
