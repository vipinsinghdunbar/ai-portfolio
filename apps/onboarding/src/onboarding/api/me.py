"""``GET /api/v1/me``: who the caller is and their role here, so the UI can hide actions."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from portfolio_auth import Principal, current_principal
from pydantic import BaseModel

from onboarding.labels.service import PRODUCT

router = APIRouter(prefix="/api/v1", tags=["me"])


class Me(BaseModel):
    subject: str
    kind: str
    role: str | None
    scopes: list[str]


@router.get("/me", summary="The signed-in principal and their role on this product")
def me(principal: Principal = Depends(current_principal)) -> Me:  # noqa: B008
    role = principal.role_for(PRODUCT)
    return Me(
        subject=principal.subject,
        kind=principal.kind,
        role=role.name.lower() if role is not None else None,
        scopes=sorted(principal.scopes),
    )
