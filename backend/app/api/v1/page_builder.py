"""Page builder API endpoints: save/load documents and list components."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.content.service import ContentService
from app.core.container import get_container
from app.core.exceptions import ValidationError
from app.page_builder.models import PageDocument
from app.page_builder.registry import get_default_registry
from app.page_builder.renderer import PageRenderer
from app.page_builder.schema import PageDocumentSchema, validate_document
from app.security.dependencies import DbSession, require_permission
from app.security.rbac import Permissions
from app.users.models import User

router = APIRouter(prefix="/page-builder", tags=["page-builder"])


@router.get("/components")
def list_components(_user=Depends(require_permission(Permissions.CONTENT_VIEW))):
    reg = get_default_registry()
    return [
        {
            "type": c.type,
            "kind": c.kind,
            "label": c.label,
            "description": c.description,
            "can_have_children": c.can_have_children,
            "props": [
                {
                    "name": p.name,
                    "type": p.type,
                    "required": p.required,
                    "default": p.default,
                    "options": p.options,
                }
                for p in c.props
            ],
        }
        for c in reg.all()
    ]


@router.get("/documents/{content_id}")
def get_document(
    content_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.CONTENT_VIEW)),
):
    doc = db.get(PageDocument, content_id)  # content_id is the PK via unique FK
    # PageDocument PK is its own id; look up by content_id instead:
    from sqlalchemy import select

    doc = db.scalar(select(PageDocument).where(PageDocument.content_id == content_id))
    if doc is None:
        return {
            "content_id": content_id,
            "document": {"version": 1, "nodes": [], "global_styles": {}},
            "css": None,
        }
    return {"content_id": content_id, "document": doc.document, "css": doc.css}


@router.put("/documents/{content_id}")
def save_document(
    content_id: int,
    payload: dict,
    db: DbSession,
    user: User = Depends(require_permission(Permissions.CONTENT_EDIT_ANY, require_site=True)),
):
    # Ensure the content exists and is a page.
    content = ContentService().get_content(db, content_id)
    if content.type != "page":
        raise ValidationError("Page builder documents can only be attached to pages.")

    document = payload.get("document") if isinstance(payload, dict) else None
    if document is None:
        raise ValidationError("Missing 'document' field.")
    validated: PageDocumentSchema = validate_document(document)
    css = payload.get("css") if isinstance(payload, dict) else None

    from sqlalchemy import select

    existing = db.scalar(select(PageDocument).where(PageDocument.content_id == content_id))
    if existing is None:
        existing = PageDocument(
            content_id=content_id, document=validated.model_dump(), css=css, version=1
        )
        db.add(existing)
    else:
        existing.document = validated.model_dump()
        existing.css = css
        existing.version += 1
    db.commit()
    return {"content_id": content_id, "version": existing.version}


@router.post("/render")
def render_document(payload: dict, _user=Depends(require_permission(Permissions.CONTENT_VIEW))):
    """Render a document to HTML (preview)."""
    document = payload.get("document") if isinstance(payload, dict) else payload
    if document is None:
        raise ValidationError("Missing 'document' field.")
    validated = validate_document(document)
    container = get_container()
    html = PageRenderer(hooks=container.hooks).render(validated)
    return {"html": html}
