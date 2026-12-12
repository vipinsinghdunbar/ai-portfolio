"""Sample-file endpoints (P1-2): upload, list, delete."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, UploadFile
from portfolio_auth import Principal, Role, require_role
from sqlalchemy import Connection

from onboarding.api.deps import actor_of, connection
from onboarding.ingest.upload import MAX_BYTES, FileTooLarge
from onboarding.service import files as svc
from onboarding.service.files import SampleFile
from onboarding.service.onboardings import PRODUCT

router = APIRouter(prefix="/api/v1", tags=["files"])

Viewer = Depends(require_role(PRODUCT, Role.VIEWER))
Builder = Depends(require_role(PRODUCT, Role.BUILDER, scope="onboardings:write"))
Conn = Depends(connection)
CHUNK = 64 * 1024


async def _read_limited(upload: UploadFile) -> bytes:
    """Read at most MAX_BYTES + 1 so an oversize file is refused without buffering it all."""
    buf = bytearray()
    while chunk := await upload.read(CHUNK):
        buf += chunk
        if len(buf) > MAX_BYTES:
            raise FileTooLarge(f"files are limited to {MAX_BYTES // (1024 * 1024)} MB")
    return bytes(buf)


@router.post("/onboardings/{onboarding_id}/files", status_code=201, summary="Upload a sample")
async def upload(
    onboarding_id: str,
    file: UploadFile,
    request: Request,
    response: Response,
    principal: Principal = Builder,
) -> SampleFile:
    data = await _read_limited(file)
    with request.app.state.engine.begin() as conn:
        item = svc.upload(
            conn,
            request.app.state.storage,
            onboarding_id,
            file.filename or "",
            data,
            actor_of(principal, request),
        )
    response.headers["Location"] = f"/api/v1/files/{item.id}"
    return item


@router.get("/onboardings/{onboarding_id}/files", summary="List an onboarding's samples")
def list_files(
    onboarding_id: str, principal: Principal = Viewer, conn: Connection = Conn
) -> list[SampleFile]:
    return svc.list_files(conn, onboarding_id)


@router.delete("/files/{file_id}", status_code=204, summary="Delete a sample (soft delete)")
def delete(
    file_id: str, request: Request, principal: Principal = Builder, conn: Connection = Conn
) -> Response:
    svc.delete_file(conn, file_id, actor_of(principal, request))
    return Response(status_code=204)
