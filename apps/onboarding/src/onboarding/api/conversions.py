"""Mappings, conversion and draft jobs, and their results (P1-8, P1-10)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from portfolio_auth import Principal, Role, require_role
from portfolio_core.errors import NotFound
from pydantic import BaseModel
from sqlalchemy import Connection

from onboarding.api.deps import actor_of, connection, row_version
from onboarding.service import conversions, drafts, mappings
from onboarding.service.conversions import ConversionRun, InvoiceDetail, RunDetail
from onboarding.service.drafts import DraftRun
from onboarding.service.mappings import Mapping, MappingIn
from onboarding.service.onboardings import PRODUCT

router = APIRouter(prefix="/api/v1", tags=["conversion"])
Viewer = Depends(require_role(PRODUCT, Role.VIEWER))
Builder = Depends(require_role(PRODUCT, Role.BUILDER, scope="onboardings:write"))
Conn = Depends(connection)


class JobAccepted(BaseModel):
    job_id: str
    status: str
    status_url: str


class Job(BaseModel):
    id: str
    kind: Literal["conversion", "draft"]
    status: str
    stage: str | None = None
    done: bool
    result_url: str
    error: str | None
    summary: dict[str, Any] | None


@router.post("/onboardings/{onboarding_id}/mappings", status_code=201, summary="Create a draft")
def create_mapping(
    onboarding_id: str,
    body: MappingIn,
    request: Request,
    response: Response,
    principal: Principal = Builder,
    conn: Connection = Conn,
) -> Mapping:
    item = mappings.create(conn, onboarding_id, body, actor_of(principal, request))
    response.headers["Location"] = f"/api/v1/mappings/{item.id}"
    response.headers["ETag"] = f'"{item.row_version}"'
    return item


@router.get("/onboardings/{onboarding_id}/mappings", summary="List an onboarding's mappings")
def list_mappings(
    onboarding_id: str, principal: Principal = Viewer, conn: Connection = Conn
) -> list[Mapping]:
    return mappings.list_for(conn, onboarding_id)


@router.get("/mappings/{mapping_id}", summary="Get a mapping")
def get_mapping(
    mapping_id: str, response: Response, principal: Principal = Viewer, conn: Connection = Conn
) -> Mapping:
    item = mappings.get(conn, mapping_id)
    response.headers["ETag"] = f'"{item.row_version}"'
    return item


@router.patch("/mappings/{mapping_id}", summary="Replace a draft's spec (If-Match)")
def patch_mapping(
    mapping_id: str,
    body: MappingIn,
    request: Request,
    response: Response,
    if_match: Annotated[str | None, Header()] = None,
    principal: Principal = Builder,
    conn: Connection = Conn,
) -> Mapping:
    item = mappings.update_spec(
        conn, mapping_id, body, row_version(if_match), actor_of(principal, request)
    )
    response.headers["ETag"] = f'"{item.row_version}"'
    return item


@router.post("/mappings/{mapping_id}:convert", status_code=202, summary="Convert all samples")
def convert(
    mapping_id: str, request: Request, response: Response, principal: Principal = Builder
) -> JobAccepted:
    with request.app.state.engine.begin() as conn:
        run = conversions.request(conn, mapping_id, actor_of(principal, request))
    request.app.state.defer_conversion(run.id)
    url = f"/api/v1/jobs/{run.id}"
    response.headers["Location"] = url
    return JobAccepted(job_id=run.id, status=run.status, status_url=url)


def _job(run: ConversionRun) -> Job:
    return Job(
        id=run.id, kind="conversion", status=run.status,
        done=run.status in {"succeeded", "partial", "failed"},
        result_url=f"/api/v1/conversion-runs/{run.id}", error=run.error, summary=run.summary,
    )  # fmt: skip


def _draft_job(run: DraftRun) -> Job:
    summary = None
    if run.status == "succeeded":
        summary = {"mapping_id": run.mapping_id, "origin": run.origin,
                   "fallback_reason": run.fallback_reason}  # fmt: skip
    return Job(
        id=run.id, kind="draft", status=run.status, stage=run.stage,
        done=run.status in {"succeeded", "failed"},
        result_url=f"/api/v1/draft-runs/{run.id}", error=run.error, summary=summary,
    )  # fmt: skip


@router.get("/jobs/{job_id}", summary="Job status (conversion or draft)")
def get_job(job_id: str, principal: Principal = Viewer, conn: Connection = Conn) -> Job:
    try:
        return _job(conversions.get_run(conn, job_id))
    except NotFound:
        pass
    try:
        return _draft_job(drafts.get_run(conn, job_id))
    except NotFound:
        raise NotFound(f"no job {job_id!r}") from None


@router.post(
    "/onboardings/{onboarding_id}/mappings:draft",
    status_code=202,
    summary="Draft a mapping with AI",
)
def request_draft(
    onboarding_id: str, request: Request, response: Response, principal: Principal = Builder
) -> JobAccepted:
    with request.app.state.engine.begin() as conn:
        run = drafts.request(conn, onboarding_id, actor_of(principal, request))
    request.app.state.defer_draft(run.id)
    url = f"/api/v1/jobs/{run.id}"
    response.headers["Location"] = url
    return JobAccepted(job_id=run.id, status=run.status, status_url=url)


@router.get("/draft-runs/{run_id}", summary="A draft run: origin, model, prompt version, cost")
def get_draft_run(run_id: str, principal: Principal = Viewer, conn: Connection = Conn) -> DraftRun:
    return drafts.get_run(conn, run_id)


@router.get("/conversion-runs/{run_id}", summary="Conversion results per invoice")
def get_run(run_id: str, principal: Principal = Viewer, conn: Connection = Conn) -> RunDetail:
    return conversions.run_detail(conn, run_id)


@router.get(
    "/converted-invoices/{invoice_id}",
    summary="A converted invoice: issues (json) or the UBL document (xml)",
    response_model=None,
)
def get_invoice(
    invoice_id: str,
    request: Request,
    format: Annotated[Literal["json", "xml"], Query()] = "json",
    principal: Principal = Viewer,
    conn: Connection = Conn,
) -> InvoiceDetail | Response:
    detail, key = conversions.invoice_detail(conn, invoice_id)
    if format == "xml":
        return Response(request.app.state.storage.get(key), media_type="application/xml")
    return detail
