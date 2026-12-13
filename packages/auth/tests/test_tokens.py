"""API token lifecycle and rejection paths (F0-3)."""

from __future__ import annotations

import pytest
from portfolio_auth import InMemoryTokenStore, Role, TokenService
from portfolio_core.ids import new_id


@pytest.fixture
def svc() -> TokenService:
    return TokenService(InMemoryTokenStore())


def test_create_and_verify(svc: TokenService) -> None:
    plain, record = svc.create("vipin", "ci", {"gate": Role.BUILDER}, ["gate:check", "eval:run"])
    assert plain.startswith("pft_")
    secret = plain.split("_", 2)[2]  # the secret itself may contain "_"
    assert secret
    assert secret not in record.secret_hash  # only the hash is stored
    p = svc.verify(plain)
    assert p is not None
    assert p.kind == "token"
    assert p.subject == "vipin"
    assert p.roles == {"gate": Role.BUILDER}
    assert p.scopes == frozenset({"gate:check", "eval:run"})


@pytest.mark.parametrize(
    "bad",
    ["", "garbage", "pft_", "pft_notanid_secret", f"pft_{new_id()}", f"pft_{new_id()}_"],
)
def test_malformed_tokens_rejected(svc: TokenService, bad: str) -> None:
    assert svc.verify(bad) is None


def test_unknown_id_rejected(svc: TokenService) -> None:
    assert svc.verify(f"pft_{new_id()}_whatever") is None


def test_wrong_secret_rejected(svc: TokenService) -> None:
    plain, record = svc.create("vipin", "ci", {"gate": Role.VIEWER}, [])
    assert svc.verify(f"pft_{record.id}_wrong-secret") is None
    assert svc.verify(plain + "x") is None


def test_revoke(svc: TokenService) -> None:
    plain, record = svc.create("vipin", "ci", {"gate": Role.VIEWER}, [])
    assert not svc.revoke(record.id, "mallory")  # only the owner can revoke
    assert svc.verify(plain) is not None
    assert svc.revoke(record.id, "vipin")
    assert svc.verify(plain) is None
    assert not svc.revoke(record.id, "vipin")  # already revoked


def test_list_for(svc: TokenService) -> None:
    svc.create("vipin", "a", {}, [])
    svc.create("vipin", "b", {}, [])
    svc.create("alice", "c", {}, [])
    assert sorted(r.name for r in svc.store.list_for("vipin")) == ["a", "b"]
