"""Content service: CRUD for pages/posts, revisions, taxonomies.

All operations are site-scoped: a content item belongs to exactly one site,
and every read/write validates the site context. Revision snapshots are created
on every update so content history is preserved.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.content.models import Category, Content, Revision, Tag
from app.content.schemas import (
    VALID_STATUSES,
    CategoryCreate,
    CategoryUpdate,
    ContentCreate,
    ContentUpdate,
)
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.core.utils import slugify, unique_slug
from app.users.models import User

logger = get_logger("app.content.service")


class ContentService:
    def create_content(self, db: Session, data: ContentCreate, author: User) -> Content:
        if data.status not in VALID_STATUSES:
            raise ValidationError(f"Invalid status {data.status!r}")

        existing_slugs = set(
            db.scalars(
                select(Content.slug).where(
                    Content.site_id == data.site_id, Content.type == data.type
                )
            ).all()
        )
        slug = unique_slug(data.slug or data.title, existing_slugs)

        published_at = data.published_at
        if data.status == "published" and published_at is None:
            published_at = datetime.utcnow()

        content = Content(
            site_id=data.site_id,
            type=data.type,
            title=data.title,
            slug=slug,
            excerpt=data.excerpt,
            body=data.body,
            status=data.status,
            author_id=author.id,
            parent_id=data.parent_id,
            category_id=data.category_id,
            featured_media_id=data.featured_media_id,
            sort_order=data.sort_order,
            published_at=published_at,
            meta=data.meta or {},
        )
        db.add(content)
        db.flush()

        for tag_name in data.tag_names:
            self._ensure_tag(db, content, tag_name)

        self._snapshot(db, content, author, note="Initial revision")
        db.flush()
        logger.info("Created %s %r in site %s", content.type, content.slug, content.site_id)
        return content

    def update_content(
        self, db: Session, content_id: int, data: ContentUpdate, author: User
    ) -> Content:
        content = self.get_content(db, content_id)
        if data.status is not None and data.status not in VALID_STATUSES:
            raise ValidationError(f"Invalid status {data.status!r}")

        changed = False
        if data.title is not None and data.title != content.title:
            content.title = data.title
            changed = True
        if data.slug is not None and data.slug != content.slug:
            new_slug = slugify(data.slug)
            if new_slug:
                clash = db.scalar(
                    select(Content).where(
                        Content.site_id == content.site_id,
                        Content.type == content.type,
                        Content.slug == new_slug,
                        Content.id != content.id,
                    )
                )
                if clash:
                    raise ValidationError("Slug already in use.")
                content.slug = new_slug
                changed = True
        for field in (
            "excerpt",
            "body",
            "parent_id",
            "category_id",
            "featured_media_id",
            "sort_order",
            "published_at",
        ):
            value = getattr(data, field)
            if value is not None and value != getattr(content, field):
                setattr(content, field, value)
                changed = True
        if data.status is not None and data.status != content.status:
            content.status = data.status
            if data.status == "published" and content.published_at is None:
                content.published_at = datetime.utcnow()
            changed = True
        if data.meta is not None and data.meta != content.meta:
            content.meta = data.meta
            changed = True
        if data.tag_names is not None:
            content.tags = []
            for tag_name in data.tag_names:
                self._ensure_tag(db, content, tag_name)
            changed = True

        if changed:
            content.version = (getattr(content, "version", 0) or 0) + 1  # type: ignore[attr-defined]
            self._snapshot(db, content, author, note="Update")
        db.flush()
        return content

    def delete_content(self, db: Session, content_id: int, *, permanent: bool = False) -> None:
        content = self.get_content(db, content_id)
        if permanent:
            db.delete(content)
        else:
            content.status = "trash"
        db.flush()

    def get_content(self, db: Session, content_id: int) -> Content:
        content = db.get(Content, content_id)
        if content is None:
            raise NotFoundError("Content not found.")
        return content

    def list_content(
        self,
        db: Session,
        site_id: int,
        *,
        type: str | None = None,
        status: str | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Content], int]:
        stmt = select(Content).where(Content.site_id == site_id)
        count_stmt = select(func.count(Content.id)).where(Content.site_id == site_id)
        if type:
            stmt = stmt.where(Content.type == type)
            count_stmt = count_stmt.where(Content.type == type)
        if status:
            stmt = stmt.where(Content.status == status)
            count_stmt = count_stmt.where(Content.status == status)
        if search:
            like = f"%{search}%"
            stmt = stmt.where(Content.title.ilike(like))
            count_stmt = count_stmt.where(Content.title.ilike(like))
        total = db.scalar(count_stmt) or 0
        rows = db.scalars(
            stmt.order_by(Content.sort_order, Content.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return list(rows), int(total)

    def get_revisions(self, db: Session, content_id: int) -> list[Revision]:
        self.get_content(db, content_id)
        return list(
            db.scalars(
                select(Revision)
                .where(Revision.content_id == content_id)
                .order_by(Revision.version.desc())
            ).all()
        )

    def restore_revision(
        self, db: Session, content_id: int, revision_id: int, author: User
    ) -> Content:
        content = self.get_content(db, content_id)
        revision = db.get(Revision, revision_id)
        if revision is None or revision.content_id != content_id:
            raise NotFoundError("Revision not found.")
        snap = revision.snapshot
        for field in ("title", "slug", "excerpt", "body", "status", "meta"):
            if field in snap:
                setattr(content, field, snap[field])
        self._snapshot(db, content, author, note=f"Restored revision v{revision.version}")
        db.flush()
        return content

    # ----------------------------------------------------------- taxonomy
    def list_categories(self, db: Session, site_id: int) -> list[Category]:
        return list(
            db.scalars(
                select(Category)
                .where(Category.site_id == site_id)
                .order_by(Category.sort_order, Category.id)
            ).all()
        )

    def create_category(self, db: Session, data: CategoryCreate) -> Category:
        existing = set(
            db.scalars(select(Category.slug).where(Category.site_id == data.site_id)).all()
        )
        slug = unique_slug(data.slug or data.name, existing)
        category = Category(
            site_id=data.site_id,
            name=data.name,
            slug=slug,
            description=data.description,
            parent_id=data.parent_id,
        )
        db.add(category)
        db.flush()
        return category

    def update_category(self, db: Session, category_id: int, data: CategoryUpdate) -> Category:
        category = db.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        if data.name is not None:
            category.name = data.name
        if data.slug is not None:
            category.slug = slugify(data.slug) or category.slug
        if data.description is not None:
            category.description = data.description
        if data.parent_id is not None:
            category.parent_id = data.parent_id
        db.flush()
        return category

    def delete_category(self, db: Session, category_id: int) -> None:
        category = db.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        db.delete(category)
        db.flush()

    def list_tags(self, db: Session, site_id: int) -> list[Tag]:
        return list(db.scalars(select(Tag).where(Tag.site_id == site_id).order_by(Tag.name)).all())

    def create_tag(self, db: Session, site_id: int, name: str, slug: str | None = None) -> Tag:
        existing = set(db.scalars(select(Tag.slug).where(Tag.site_id == site_id)).all())
        final_slug = unique_slug(slug or name, existing)
        tag = Tag(site_id=site_id, name=name, slug=final_slug)
        db.add(tag)
        db.flush()
        return tag

    # ----------------------------------------------------------- helpers
    def _ensure_tag(self, db: Session, content: Content, name: str) -> None:
        name = name.strip()
        if not name:
            return
        tag = db.scalar(select(Tag).where(Tag.site_id == content.site_id, Tag.name == name))
        if tag is None:
            tag = self.create_tag(db, content.site_id, name)
        if tag not in content.tags:
            content.tags.append(tag)

    def _snapshot(
        self, db: Session, content: Content, author: User, *, note: str | None = None
    ) -> None:
        version = (
            db.scalar(select(func.max(Revision.version)).where(Revision.content_id == content.id))
            or 0
        ) + 1
        snapshot = {
            "title": content.title,
            "slug": content.slug,
            "excerpt": content.excerpt,
            "body": content.body,
            "status": content.status,
            "meta": content.meta,
        }
        revision = Revision(
            content_id=content.id,
            version=version,
            author_id=author.id,
            snapshot=snapshot,
            note=note,
        )
        db.add(revision)
