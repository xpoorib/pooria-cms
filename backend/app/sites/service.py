"""Site and domain service layer with tenant helpers."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.sites.models import Domain, Site
from app.sites.schemas import DomainCreate, SiteCreate, SiteUpdate

logger = get_logger("app.sites.service")


class SiteService:
    def create_site(self, db: Session, data: SiteCreate) -> Site:
        if self.get_site_by_slug(db, data.slug):
            raise ConflictError("A site with this slug already exists.")
        if data.is_default:
            self._clear_other_defaults(db)
        site = Site(
            name=data.name,
            slug=data.slug,
            description=data.description,
            is_default=data.is_default,
            locale=data.locale,
            timezone=data.timezone,
            settings=data.settings,
        )
        db.add(site)
        db.flush()
        logger.info("Created site %r", site.slug)
        return site

    def update_site(self, db: Session, site_id: int, data: SiteUpdate) -> Site:
        site = self.get_site(db, site_id)
        if data.name is not None:
            site.name = data.name
        if data.description is not None:
            site.description = data.description
        if data.is_active is not None:
            site.is_active = data.is_active
        if data.locale is not None:
            site.locale = data.locale
        if data.timezone is not None:
            site.timezone = data.timezone
        if data.settings is not None:
            site.settings = data.settings
        db.flush()
        return site

    def delete_site(self, db: Session, site_id: int) -> None:
        site = self.get_site(db, site_id)
        if site.is_default:
            raise ConflictError("The default site cannot be deleted.")
        db.delete(site)
        db.flush()

    def get_site(self, db: Session, site_id: int) -> Site:
        site = db.get(Site, site_id)
        if site is None:
            raise NotFoundError("Site not found.")
        return site

    def get_site_by_slug(self, db: Session, slug: str) -> Site | None:
        return db.scalar(select(Site).where(Site.slug == slug))

    def get_default_site(self, db: Session) -> Site | None:
        return db.scalar(select(Site).where(Site.is_default.is_(True), Site.is_active.is_(True)))

    def list_sites(self, db: Session, offset: int = 0, limit: int = 50) -> tuple[list[Site], int]:
        total = db.scalar(select(func.count(Site.id))) or 0
        rows = db.scalars(select(Site).order_by(Site.id).offset(offset).limit(limit)).all()
        return list(rows), int(total)

    def ensure_default_site(self, db: Session) -> Site:
        """Return the default site, creating one if none exists."""
        site = self.get_default_site(db)
        if site is not None:
            return site
        site = Site(
            name="Primary Site",
            slug="primary",
            description="Default site created at install time.",
            is_default=True,
        )
        db.add(site)
        db.flush()
        logger.info("Created default site at install")
        return site

    # ------------------------------------------------------------- domains
    def add_domain(self, db: Session, site_id: int, data: DomainCreate) -> Domain:
        site = self.get_site(db, site_id)
        if db.scalar(select(Domain).where(Domain.hostname == data.hostname)):
            raise ConflictError("A domain with this hostname already exists.")
        if data.is_primary:
            self._clear_other_primary_domains(db, site_id)
        domain = Domain(
            site_id=site.id,
            hostname=data.hostname.lower().strip(),
            is_primary=data.is_primary,
            is_active=True,
        )
        db.add(domain)
        db.flush()
        return domain

    def remove_domain(self, db: Session, site_id: int, domain_id: int) -> None:
        domain = db.get(Domain, domain_id)
        if domain is None or domain.site_id != site_id:
            raise NotFoundError("Domain not found.")
        db.delete(domain)
        db.flush()

    def list_domains(self, db: Session, site_id: int) -> list[Domain]:
        return list(
            db.scalars(select(Domain).where(Domain.site_id == site_id).order_by(Domain.id)).all()
        )

    def resolve_site_by_host(self, db: Session, host: str) -> Site | None:
        """Resolve a site by hostname (domain routing)."""
        host = host.lower().split(":")[0]
        domain = db.scalar(
            select(Domain).where(Domain.hostname == host, Domain.is_active.is_(True))
        )
        if domain is None:
            return None
        return domain.site

    # ------------------------------------------------------------- helpers
    def _clear_other_defaults(self, db: Session) -> None:
        db.query(Site).filter(Site.is_default.is_(True)).update({Site.is_default: False})

    def _clear_other_primary_domains(self, db: Session, site_id: int) -> None:
        db.query(Domain).filter(Domain.site_id == site_id, Domain.is_primary.is_(True)).update(
            {Domain.is_primary: False}
        )
