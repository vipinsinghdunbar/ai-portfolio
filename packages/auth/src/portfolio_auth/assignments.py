"""Role assignment lookup (per product), with SQL and in-memory stores."""

from __future__ import annotations

from typing import Protocol

from sqlalchemy import Engine, Table, delete, insert, select

from portfolio_auth.roles import Role


class RoleStore(Protocol):
    """Where a user's per-product roles come from."""

    def roles_for(self, user_id: str) -> dict[str, Role]:
        """Return ``{product: role}`` for the user (empty if none)."""
        ...


class StaticRoleStore:
    """Roles from configuration.

    Example: ``AUTH_ROLES="vipinsinghdunbar:*:admin,alice:onboarding:builder"``.
    """

    def __init__(self, assignments: dict[str, dict[str, Role]] | None = None) -> None:
        self._a = assignments or {}

    @classmethod
    def from_spec(cls, spec: str) -> StaticRoleStore:
        """Parse ``user:product:role`` triples separated by commas."""
        out: dict[str, dict[str, Role]] = {}
        for item in filter(None, (s.strip() for s in spec.split(","))):
            parts = item.split(":")
            if len(parts) != 3:
                raise ValueError(f"expected user:product:role, got {item!r}")
            user, product, role = parts
            out.setdefault(user, {})[product] = Role.parse(role)
        return cls(out)

    def roles_for(self, user_id: str) -> dict[str, Role]:
        """Return ``{product: role}`` for the user."""
        return dict(self._a.get(user_id, {}))


class SqlRoleStore:
    """Roles from the ``role_assignment`` table."""

    def __init__(self, engine: Engine, table: Table) -> None:
        self._engine, self._t = engine, table

    def roles_for(self, user_id: str) -> dict[str, Role]:
        """Return ``{product: role}`` for the user."""
        with self._engine.connect() as c:
            rows = c.execute(select(self._t).where(self._t.c.user_id == user_id)).mappings()
            return {r["product"]: Role.parse(r["role"]) for r in rows}

    def grant(self, user_id: str, product: str, role: Role, granted_by: str) -> None:
        """Set ``user_id``'s role for ``product`` (replacing any previous one)."""
        with self._engine.begin() as c:
            c.execute(
                delete(self._t).where(self._t.c.user_id == user_id, self._t.c.product == product)
            )
            c.execute(
                insert(self._t).values(
                    user_id=user_id, product=product, role=role.name.lower(), granted_by=granted_by
                )
            )
