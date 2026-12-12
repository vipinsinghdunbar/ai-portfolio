"""Role ordering and per-product checks, including every boundary (F0-3)."""

from __future__ import annotations

import pytest
from portfolio_auth import ALL_PRODUCTS, ANONYMOUS_DEMO, Principal, Role, StaticRoleStore

ORDER = [Role.VIEWER, Role.BUILDER, Role.REVIEWER, Role.APPROVER, Role.ADMIN]


@pytest.mark.parametrize("held", ORDER)
@pytest.mark.parametrize("needed", ORDER)
def test_role_boundaries(held: Role, needed: Role) -> None:
    p = Principal(subject="u", kind="user", roles={"gate": held})
    assert p.has_role("gate", needed) is (held >= needed)


def test_role_on_other_product_does_not_count() -> None:
    p = Principal(subject="u", kind="user", roles={"onboarding": Role.ADMIN})
    assert not p.has_role("gate", Role.VIEWER)
    assert p.role_for("gate") is None


def test_global_assignment_and_highest_wins() -> None:
    p = Principal(
        subject="u", kind="user", roles={ALL_PRODUCTS: Role.VIEWER, "gate": Role.APPROVER}
    )
    assert p.role_for("gate") is Role.APPROVER
    assert p.role_for("planner") is Role.VIEWER


def test_anonymous_demo_is_viewer_only() -> None:
    assert ANONYMOUS_DEMO.has_role("gate", Role.VIEWER)
    assert not ANONYMOUS_DEMO.has_role("gate", Role.BUILDER)


def test_parse() -> None:
    assert Role.parse(" Approver ") is Role.APPROVER
    with pytest.raises(ValueError, match="unknown role"):
        Role.parse("superuser")


def test_static_store_from_spec() -> None:
    store = StaticRoleStore.from_spec("vipin:*:admin, alice:onboarding:builder,")
    assert store.roles_for("vipin") == {"*": Role.ADMIN}
    assert store.roles_for("alice") == {"onboarding": Role.BUILDER}
    assert store.roles_for("nobody") == {}
    with pytest.raises(ValueError, match="user:product:role"):
        StaticRoleStore.from_spec("alice:builder")
