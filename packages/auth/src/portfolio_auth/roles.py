"""Ordered roles: viewer < builder < reviewer < approver < admin, assigned per product."""

from __future__ import annotations

from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, Field

Kind = Literal["user", "token", "anonymous"]


class Role(IntEnum):
    """A higher role includes every permission of the lower ones."""

    VIEWER = 10
    BUILDER = 20
    REVIEWER = 30
    APPROVER = 40
    ADMIN = 50

    @classmethod
    def parse(cls, name: str) -> Role:
        """Parse a role name such as ``"approver"`` (case-insensitive)."""
        try:
            return cls[name.strip().upper()]
        except KeyError as exc:
            raise ValueError(f"unknown role {name!r}") from exc


ALL_PRODUCTS = "*"


class Principal(BaseModel):
    """Who is calling: a signed-in user, an API token, or an anonymous demo visitor."""

    subject: str
    kind: Kind
    roles: dict[str, Role] = Field(default_factory=dict)
    scopes: frozenset[str] = frozenset()

    def role_for(self, product: str) -> Role | None:
        """Highest role for ``product``, counting a global (``*``) assignment."""
        candidates = [r for p, r in self.roles.items() if p in (product, ALL_PRODUCTS)]
        return max(candidates) if candidates else None

    def has_role(self, product: str, minimum: Role) -> bool:
        """True if the principal holds ``minimum`` or a higher role for ``product``."""
        role = self.role_for(product)
        return role is not None and role >= minimum


ANONYMOUS_DEMO = Principal(subject="anonymous", kind="anonymous", roles={ALL_PRODUCTS: Role.VIEWER})
