"""Media service: validated uploads, library management, thumbnails.

Security: every upload is validated against an allowlist of extensions, a size
limit, and a sanitized filename. The storage path is built from a generated
filename (never the user-supplied name) so path traversal is impossible. MIME
type is sniffed from the extension, not trusted from the client.
"""

from __future__ import annotations

import secrets
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.media.models import MediaItem
from app.media.schemas import MediaUpdate
from app.storage import LocalStorage, get_storage

logger = get_logger("app.media.service")

_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp", "svg"}
_MIME_BY_EXT = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "svg": "image/svg+xml",
    "pdf": "application/pdf",
    "txt": "text/plain",
    "md": "text/markdown",
    "zip": "application/zip",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class MediaService:
    def __init__(self, storage: LocalStorage | None = None) -> None:
        self.storage = storage or get_storage()
        self.settings = get_settings()

    def upload(
        self, db: Session, site_id: int, uploader_id: int, filename: str, content: bytes
    ) -> MediaItem:
        if not filename:
            raise ValidationError("Filename is required.")
        ext = Path(filename).suffix.lower().lstrip(".")
        allowed = self.settings.allowed_upload_ext_set
        if ext not in allowed:
            raise ValidationError(f"File type .{ext} is not allowed.")
        if len(content) > self.settings.media_upload_max_bytes:
            raise ValidationError("File exceeds the maximum upload size.")

        # Generate a unique, safe filename. Never use the user's original name
        # on disk — only store it as metadata.
        token = secrets.token_hex(8)
        stored_name = f"{token}.{ext}"
        rel_path = f"media/{site_id}/{stored_name}"

        import io

        self.storage.save(rel_path, io.BytesIO(content))

        mime = _MIME_BY_EXT.get(ext, "application/octet-stream")
        width = height = None
        if ext in _IMAGE_EXTENSIONS:
            width, height = _safe_image_size(self.storage.abspath(rel_path), ext)

        item = MediaItem(
            site_id=site_id,
            uploaded_by=uploader_id,
            filename=stored_name,
            original_filename=Path(filename).name,
            mime_type=mime,
            size_bytes=len(content),
            storage_path=rel_path,
            width=width,
            height=height,
        )
        db.add(item)
        db.flush()
        logger.info("Uploaded media %s for site %s", stored_name, site_id)
        return item

    def list_media(
        self, db: Session, site_id: int, offset: int = 0, limit: int = 50
    ) -> tuple[list[MediaItem], int]:
        total = db.scalar(select(func.count(MediaItem.id)).where(MediaItem.site_id == site_id)) or 0
        rows = db.scalars(
            select(MediaItem)
            .where(MediaItem.site_id == site_id)
            .order_by(MediaItem.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return list(rows), int(total)

    def get(self, db: Session, media_id: int) -> MediaItem:
        item = db.get(MediaItem, media_id)
        if item is None:
            raise NotFoundError("Media item not found.")
        return item

    def update(self, db: Session, media_id: int, data: MediaUpdate) -> MediaItem:
        item = self.get(db, media_id)
        if data.alt_text is not None:
            item.alt_text = data.alt_text
        if data.title is not None:
            item.title = data.title
        if data.caption is not None:
            item.caption = data.caption
        db.flush()
        return item

    def delete(self, db: Session, media_id: int) -> None:
        item = self.get(db, media_id)
        try:
            self.storage.delete(item.storage_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not delete file %s: %s", item.storage_path, exc)
        db.delete(item)
        db.flush()

    def url_for(self, item: MediaItem) -> str:
        return f"/media/{item.site_id}/{item.filename}"


def _safe_image_size(path: str, ext: str) -> tuple[int | None, int | None]:
    """Read image dimensions without executing untrusted content."""
    try:
        if ext == "svg":
            return None, None  # SVG dimensions are not meaningful for layout
        from PIL import Image  # type: ignore

        with Image.open(path) as img:
            return img.size
    except Exception:  # noqa: BLE001
        return None, None
