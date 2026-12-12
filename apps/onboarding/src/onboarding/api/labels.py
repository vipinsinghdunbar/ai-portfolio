"""Gold-label review endpoints (P1-D3): reviewers read, approvers decide."""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import APIRouter, Depends, Request
from portfolio_audit import ActorType
from portfolio_auth import Principal, Role, require_role
from sqlalchemy import Connection, Engine

from onboarding.labels.service import (
    PRODUCT,
    DecisionIn,
    LabelDetail,
    LabelSummary,
    decide,
    get_label,
    list_labels,
)

router = APIRouter(prefix="/api/v1/eval/labels", tags=["eval labels"])


def connection(request: Request) -> Iterator[Connection]:
    """One transaction per request: committed on success, rolled back on any error."""
    engine: Engine = request.app.state.engine
    with engine.begin() as conn:
        yield conn


Reviewer = Depends(require_role(PRODUCT, Role.REVIEWER))
Approver = Depends(require_role(PRODUCT, Role.APPROVER, scope="labels:decide"))
Conn = Depends(connection)


@router.get("", summary="Review state of every draft gold mapping")
def labels_index(principal: Principal = Reviewer, conn: Connection = Conn) -> list[LabelSummary]:
    return list_labels(conn)


@router.get("/{template_id}", summary="One gold mapping with SYNTHETIC example values")
def labels_detail(
    template_id: str, principal: Principal = Reviewer, conn: Connection = Conn
) -> LabelDetail:
    return get_label(conn, template_id, actor=principal.subject)


@router.post("/{template_id}/decision", summary="Approve or reject a gold mapping")
def labels_decide(
    template_id: str,
    body: DecisionIn,
    request: Request,
    principal: Principal = Approver,
    conn: Connection = Conn,
) -> LabelSummary:
    actor_type = ActorType.USER if principal.kind == "user" else ActorType.SERVICE
    return decide(
        conn,
        template_id,
        body,
        actor=principal.subject,
        actor_type=actor_type,
        request_id=getattr(request.state, "request_id", None),
    )
