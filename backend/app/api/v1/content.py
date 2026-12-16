"""Content (pages/posts), revisions, categories, and tags API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.content.schemas import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    ContentCreate,
    ContentOut,
    ContentUpdate,
    RevisionOut,
    TagCreate,
    TagOut,
)
from app.content.service import ContentService
from app.security.dependencies import (
    DbSession,
    require_permission,
    require_permission_or_raise,
)
from app.security.rbac import Permissions
from app.users.models import User

_PUBLISH_STATUSES = {"published", "scheduled"}

router = APIRouter(prefix="/content", tags=["content"])
tax_router = APIRouter(prefix="/taxonomy", tags=["taxonomy"])


def _service() -> ContentService:
    return ContentService()


def _to_out(content) -> ContentOut:
    return ContentOut(
        id=content.id,
        site_id=content.site_id,
        type=content.type,
        title=content.title,
        slug=content.slug,
        excerpt=content.excerpt,
        body=content.body,
        status=content.status,
        author_id=content.author_id,
        parent_id=content.parent_id,
        category_id=content.category_id,
        featured_media_id=content.featured_media_id,
        sort_order=content.sort_order,
        published_at=content.published_at,
        meta=content.meta,
        tags=[t.name for t in content.tags],
        created_at=content.created_at,
        updated_at=content.updated_at,
    )


@router.post("", response_model=ContentOut, status_code=201)
def create_content(
    payload: ContentCreate,
    db: DbSession,
    user: User = Depends(require_permission(Permissions.CONTENT_CREATE, require_site=True)),
):
    if payload.status in _PUBLISH_STATUSES:
        require_permission_or_raise(db, user, Permissions.CONTENT_PUBLISH, payload.site_id)
    content = _service().create_content(db, payload, user)
    db.commit()
    return _to_out(content)


@router.get("", response_model=list[ContentOut])
def list_content(
    db: DbSession,
    site_id: int = Query(...),
    type: str | None = Query(None),
    status: str | None = Query(None),
    search: str | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _user=Depends(require_permission(Permissions.CONTENT_VIEW, require_site=True)),
):
    rows, _total = _service().list_content(
        db, site_id, type=type, status=status, search=search, offset=offset, limit=limit
    )
    return [_to_out(c) for c in rows]


@router.get("/{content_id}", response_model=ContentOut)
def get_content(
    content_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_VIEW)),
):
    return _to_out(_service().get_content(db, content_id))


@router.patch("/{content_id}", response_model=ContentOut)
def update_content(
    content_id: int,
    payload: ContentUpdate,
    db: DbSession,
    user: User = Depends(require_permission(Permissions.CONTENT_EDIT_ANY, require_site=True)),
):
    if payload.status in _PUBLISH_STATUSES:
        existing = _service().get_content(db, content_id)
        require_permission_or_raise(db, user, Permissions.CONTENT_PUBLISH, existing.site_id)
    content = _service().update_content(db, content_id, payload, user)
    db.commit()
    return _to_out(content)


@router.delete("/{content_id}", status_code=204)
def delete_content(
    content_id: int,
    db: DbSession,
    permanent: bool = False,
    _user=Depends(require_permission(Permissions.CONTENT_DELETE)),
):
    _service().delete_content(db, content_id, permanent=permanent)
    db.commit()


# ------------------------------------------------------------- revisions
@router.get("/{content_id}/revisions", response_model=list[RevisionOut])
def list_revisions(
    content_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_VIEW)),
):
    return _service().get_revisions(db, content_id)


@router.post("/{content_id}/revisions/{revision_id}/restore", response_model=ContentOut)
def restore_revision(
    content_id: int,
    revision_id: int,
    db: DbSession,
    user: User = Depends(require_permission(Permissions.CONTENT_EDIT_ANY)),
):
    content = _service().restore_revision(db, content_id, revision_id, user)
    db.commit()
    return _to_out(content)


# ------------------------------------------------------------- taxonomy
@tax_router.get("/categories", response_model=list[CategoryOut])
def list_categories(
    db: DbSession,
    site_id: int = Query(...),
    _user=Depends(require_permission(Permissions.CONTENT_VIEW, require_site=True)),
):
    return _service().list_categories(db, site_id)


@tax_router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(
    payload: CategoryCreate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_CREATE, require_site=True)),
):
    category = _service().create_category(db, payload)
    db.commit()
    return category


@tax_router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_EDIT_ANY)),
):
    category = _service().update_category(db, category_id, payload)
    db.commit()
    return category


@tax_router.delete("/categories/{category_id}", status_code=204)
def delete_category(
    category_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_DELETE)),
):
    _service().delete_category(db, category_id)
    db.commit()


@tax_router.get("/tags", response_model=list[TagOut])
def list_tags(
    db: DbSession,
    site_id: int = Query(...),
    _user=Depends(require_permission(Permissions.CONTENT_VIEW, require_site=True)),
):
    return _service().list_tags(db, site_id)


@tax_router.post("/tags", response_model=TagOut, status_code=201)
def create_tag(
    payload: TagCreate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_CREATE, require_site=True)),
):
    tag = _service().create_tag(db, payload.site_id, payload.name, payload.slug)
    db.commit()
    return tag
