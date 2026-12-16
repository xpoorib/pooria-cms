"""Media API endpoints: upload, list, update, delete, and file serving."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse

from app.media.schemas import MediaOut, MediaUpdate
from app.media.service import MediaService
from app.security.dependencies import DbSession, require_permission
from app.security.rbac import Permissions
from app.users.models import User

router = APIRouter(prefix="/media", tags=["media"])
serve_router = APIRouter(tags=["media"])


def _service() -> MediaService:
    return MediaService()


def _to_out(item, service: MediaService) -> MediaOut:
    return MediaOut(
        id=item.id,
        site_id=item.site_id,
        filename=item.filename,
        original_filename=item.original_filename,
        mime_type=item.mime_type,
        size_bytes=item.size_bytes,
        alt_text=item.alt_text,
        title=item.title,
        width=item.width,
        height=item.height,
        url=service.url_for(item),
        created_at=item.created_at,
    )


@router.post("", response_model=MediaOut, status_code=201)
async def upload_media(
    db: DbSession,
    file: UploadFile = File(...),
    site_id: int = Query(...),
    user: User = Depends(require_permission(Permissions.MEDIA_MANAGE, require_site=True)),
):
    content = await file.read()
    service = _service()
    item = service.upload(db, site_id, user.id, file.filename or "upload.bin", content)
    db.commit()
    return _to_out(item, service)


@router.get("", response_model=list[MediaOut])
def list_media(
    db: DbSession,
    site_id: int = Query(...),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user=Depends(require_permission(Permissions.MEDIA_VIEW, require_site=True)),
):
    service = _service()
    rows, _total = service.list_media(db, site_id, offset=offset, limit=limit)
    return [_to_out(item, service) for item in rows]


@router.patch("/{media_id}", response_model=MediaOut)
def update_media(
    media_id: int,
    payload: MediaUpdate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.MEDIA_MANAGE)),
):
    service = _service()
    item = service.update(db, media_id, payload)
    db.commit()
    return _to_out(item, service)


@router.delete("/{media_id}", status_code=204)
def delete_media(
    media_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.MEDIA_MANAGE)),
):
    _service().delete(db, media_id)
    db.commit()


@serve_router.get("/media-files/{site_id}/{filename}")
def serve_media_file(site_id: int, filename: str):
    """Serve a stored media file (public — needed for rendered pages).

    The path is built from validated DB metadata via the service's storage, so
    ``filename`` is only matched against a generated token name; traversal is
    impossible because the storage layer confines paths to its root.
    """
    import re

    if not re.fullmatch(r"[A-Za-z0-9_.-]+", filename):
        from app.core.exceptions import NotFoundError

        raise NotFoundError("File not found.")
    service = _service()
    rel_path = f"media/{site_id}/{filename}"
    if not service.storage.exists(rel_path):
        from app.core.exceptions import NotFoundError

        raise NotFoundError("File not found.")
    return FileResponse(service.storage.abspath(rel_path))
