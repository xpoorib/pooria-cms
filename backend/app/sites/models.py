"""Site and Domain models — the multi-tenant backbone."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, IntPK, TimestampMixin
from app.database.types import JSONB


class Site(Base, IntPK, TimestampMixin):
    """A website (tenant) managed by the CMS."""

    __tablename__ = "sites"
    __table_args__ = (UniqueConstraint("slug", name="uq_sites_slug"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    locale: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)
    settings: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    domains: Mapped[list[Domain]] = relationship(
        back_populates="site", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Site {self.slug}>"


class Domain(Base, IntPK, TimestampMixin):
    """A hostname mapped to a site for domain-based routing."""

    __tablename__ = "domains"
    __table_args__ = (UniqueConstraint("hostname", name="uq_domains_hostname"),)

    site_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False
    )
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site: Mapped[Site] = relationship(back_populates="domains")

    def __repr__(self) -> str:
        return f"<Domain {self.hostname}>"
