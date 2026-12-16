"""Content, Revision, Category, and Tag models.

A single polymorphic ``Content`` table backs pages, posts, and custom post
types, discriminated by ``type``. This keeps relationships (taxonomies,
revisions, media) uniform while letting the service layer expose type-specific
behavior and validation.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IntPK, TimestampMixin
from app.database.types import JSONB

# Content <-> Tag (many-to-many)
content_tags = Table(
    "content_tags",
    Base.metadata,
    Column("content_id", Integer, ForeignKey("content.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Content(Base, IntPK, TimestampMixin):
    """A content item: a page, post, or custom post type entry."""

    __tablename__ = "content"
    __table_args__ = (
        UniqueConstraint("site_id", "type", "slug", name="uq_content_site_type_slug"),
    )

    site_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(40), default="post", nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    author_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("content.id", ondelete="SET NULL"), nullable=True
    )
    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    featured_media_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("media_items.id", ondelete="SET NULL"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Flexible data: SEO meta, custom fields, builder reference, etc.
    meta: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    author = relationship("User", lazy="selectin", foreign_keys=[author_id])
    category = relationship("Category", lazy="selectin", foreign_keys=[category_id])
    tags: Mapped[list[Tag]] = relationship(secondary=content_tags, lazy="selectin")
    revisions: Mapped[list[Revision]] = relationship(
        back_populates="content", cascade="all, delete-orphan", order_by="Revision.version.desc()"
    )

    def __repr__(self) -> str:
        return f"<Content {self.type}:{self.slug}>"


class Revision(Base, IntPK, TimestampMixin):
    """A versioned snapshot of a content item."""

    __tablename__ = "revisions"

    content_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("content.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    author_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    content: Mapped[Content] = relationship(back_populates="revisions")

    def __repr__(self) -> str:
        return f"<Revision content={self.content_id} v={self.version}>"


class Category(Base, IntPK, TimestampMixin):
    """A hierarchical category within a site."""

    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("site_id", "slug", name="uq_categories_site_slug"),)

    site_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    def __repr__(self) -> str:
        return f"<Category {self.slug}>"


class Tag(Base, IntPK, TimestampMixin):
    """A flat tag within a site."""

    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("site_id", "slug", name="uq_tags_site_slug"),)

    site_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)

    def __repr__(self) -> str:
        return f"<Tag {self.slug}>"
