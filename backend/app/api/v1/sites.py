"""Sites and domains API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.security.dependencies import DbSession, require_permission
from app.security.rbac import Permissions
from app.sites.schemas import DomainCreate, DomainOut, SiteCreate, SiteOut, SiteUpdate
from app.sites.service import SiteService

router = APIRouter(prefix="/sites", tags=["sites"])


def _service() -> SiteService:
    return SiteService()


@router.post("", response_model=SiteOut, status_code=201)
def create_site(
    payload: SiteCreate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_MANAGE)),
):
    site = _service().create_site(db, payload)
    db.commit()
    return site


@router.get("", response_model=list[SiteOut])
def list_sites(
    db: DbSession,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user=Depends(require_permission(Permissions.SITES_VIEW)),
):
    rows, total = _service().list_sites(db, offset=offset, limit=limit)
    return rows


@router.get("/{site_id}", response_model=SiteOut)
def get_site(
    site_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_VIEW)),
):
    return _service().get_site(db, site_id)


@router.patch("/{site_id}", response_model=SiteOut)
def update_site(
    site_id: int,
    payload: SiteUpdate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_MANAGE)),
):
    site = _service().update_site(db, site_id, payload)
    db.commit()
    return site


@router.delete("/{site_id}", status_code=204)
def delete_site(
    site_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_MANAGE)),
):
    _service().delete_site(db, site_id)
    db.commit()


# ---------------------------------------------------------------- domains
@router.get("/{site_id}/domains", response_model=list[DomainOut])
def list_domains(
    site_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_MANAGE)),
):
    return _service().list_domains(db, site_id)


@router.post("/{site_id}/domains", response_model=DomainOut, status_code=201)
def add_domain(
    site_id: int,
    payload: DomainCreate,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_MANAGE)),
):
    domain = _service().add_domain(db, site_id, payload)
    db.commit()
    return domain


@router.delete("/{site_id}/domains/{domain_id}", status_code=204)
def remove_domain(
    site_id: int,
    domain_id: int,
    db: DbSession,
    _user=Depends(require_permission(Permissions.SITES_MANAGE)),
):
    _service().remove_domain(db, site_id, domain_id)
    db.commit()
