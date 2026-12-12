"""Onboarding CRUD endpoints (P1-1, PRD E1)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Query, Request, Response
from portfolio_audit import ActorType
from portfolio_auth import Principal, Role, require_role
from portfolio_core.errors import ValidationFailed
from portfolio_core.pagination import MAX_LIMIT, Page, PageParams
from sqlalchemy import Connection

from onboarding.api.deps import connection
from onboarding.service import onboardings as svc
from onboarding.service.onboardings import (
    PRODUCT,
    Onboarding,
    OnboardingIn,
    OnboardingPatch,
    OnboardingStatus,
)

router = APIRouter(prefix="/api/v1/onboardings", tags=["onboardings"])

Viewer = Depends(require_role(PRODUCT, Role.VIEWER))
Builder = Depends(require_role(PRODUCT, Role.BUILDER, scope="onboardings:write"))
Admin = Depends(require_role(PRODUCT, Role.ADMIN, scope="onboardings:write"))
Conn = Depends(connection)


def _actor(principal: Principal, request: Request) -> svc.Actor:
    return svc.Actor(
        id=principal.subject,
        type=ActorType.USER if principal.kind == "user" else ActorType.SERVICE,
        request_id=getattr(request.state, "request_id", None),
    )


def _etag(response: Response, item: Onboarding) -> Onboarding:
    response.headers["ETag"] = f'"{item.row_version}"'
    return item


def _version(if_match: str | None) -> int:
    value = (if_match or "").strip().removeprefix("W/").strip('"')
    if not value.isdigit():
        raise ValidationFailed('send If-Match with the row_version you loaded, e.g. If-Match: "3"')
    return int(value)


@router.get("", summary="List onboardings (archived hidden unless status=archived)")
def list_(
    principal: Principal = Viewer,
    conn: Connection = Conn,
    status: OnboardingStatus | None = None,
    q: Annotated[str | None, Query(max_length=200, description="search partner name")] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    cursor: str | None = None,
) -> Page[Onboarding]:
    return svc.list_onboardings(conn, PageParams(limit=limit, cursor=cursor), status=status, q=q)


@router.post("", status_code=201, summary="Create an onboarding")
def create(
    body: OnboardingIn,
    request: Request,
    response: Response,
    principal: Principal = Builder,
    conn: Connection = Conn,
) -> Onboarding:
    item = svc.create(conn, body, _actor(principal, request))
    response.headers["Location"] = f"{router.prefix}/{item.id}"
    return _etag(response, item)


@router.get("/{onboarding_id}", summary="One onboarding")
def detail(
    onboarding_id: str, response: Response, principal: Principal = Viewer, conn: Connection = Conn
) -> Onboarding:
    return _etag(response, svc.get(conn, onboarding_id))


@router.patch("/{onboarding_id}", summary="Update an onboarding (If-Match: row_version)")
def patch(
    onboarding_id: str,
    body: OnboardingPatch,
    request: Request,
    response: Response,
    if_match: Annotated[str | None, Header()] = None,
    principal: Principal = Builder,
    conn: Connection = Conn,
) -> Onboarding:
    item = svc.update_onboarding(
        conn, onboarding_id, body, _version(if_match), _actor(principal, request)
    )
    return _etag(response, item)


@router.post("/{onboarding_id}:archive", summary="Archive an onboarding")
def archive(
    onboarding_id: str,
    request: Request,
    response: Response,
    reason: Annotated[str | None, Body(embed=True, max_length=2000)] = None,
    principal: Principal = Builder,
    conn: Connection = Conn,
) -> Onboarding:
    return _etag(response, svc.archive(conn, onboarding_id, _actor(principal, request), reason))


@router.post("/{onboarding_id}:restore", summary="Restore an archived onboarding (admin)")
def restore(
    onboarding_id: str,
    request: Request,
    response: Response,
    principal: Principal = Admin,
    conn: Connection = Conn,
) -> Onboarding:
    return _etag(response, svc.restore(conn, onboarding_id, _actor(principal, request)))
