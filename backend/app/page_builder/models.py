"""Page builder document model.

A page's visual structure is stored as a validated JSON document on this model,
linked to its :class:`Content` row (the page). The document tree is versioned
through the content revision system: each save can snapshot the document.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IntPK, TimestampMixin
from app.database.types import JSONB


class PageDocument(Base, IntPK, TimestampMixin):
    """The validated builder document for a page."""

    __tablename__ = "page_documents"

    content_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("content.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # The validated node tree (see app.page_builder.schema).
    document: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    css: Mapped[str | None] = mapped_column(String, nullable=True)

    content = relationship("Content", lazy="selectin")

    def __repr__(self) -> str:
        return f"<PageDocument content={self.content_id} v={self.version}>"
