"""Authentication endpoints: login, logout, current user, initial setup."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from app.core.container import get_container
from app.core.exceptions import ConflictError, SetupRequiredError
from app.security.dependencies import (
    CurrentUserDep,
    DbSession,
    OptionalUserDep,
    get_auth_service,
)
from app.security.sessions import AuthService
from app.sites.service import SiteService
from app.users.models import User
from app.users.schemas import CurrentUser, LoginRequest, UserCreate
from app.users.service import UserService

router = APIRouter(prefix="/auth", tags=["auth"])


def _settings():
    from app.core.config import get_settings

    return get_settings()


def _is_initialized(db) -> bool:
    """True if at least one user exists."""
    count = db.scalar(select(func.count(User.id))) or 0
    return count > 0


@router.post("/login", response_model=CurrentUser)
def login(
    payload: LoginRequest,
    request: Request,
    db: DbSession,
    auth: AuthService = Depends(get_auth_service),
):
    settings = _settings()
    # Allow login only after setup, unless explicitly in a pre-setup dev mode.
    if not settings.setup_completed and not _is_initialized(db):
        raise SetupRequiredError("Initial setup has not been completed.")
    user = auth.login(db, request, str(payload.email), payload.password)
    users = UserService(hasher=get_container().password_hasher)
    roles = users.resolve_roles(db, user, site_id=None)
    perms = users.resolve_permissions(db, user, site_id=None)
    return CurrentUser(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        is_staff=user.is_staff,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        roles=roles,
        permissions=perms,
    )


@router.post("/logout")
def logout(request: Request, auth: AuthService = Depends(get_auth_service)):
    auth.logout(request)
    return {"ok": True}


@router.get("/me", response_model=CurrentUser)
def me(user: CurrentUserDep, db: DbSession):
    users = UserService(hasher=get_container().password_hasher)
    roles = users.resolve_roles(db, user, site_id=None)
    perms = users.resolve_permissions(db, user, site_id=None)
    return CurrentUser(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        is_staff=user.is_staff,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        roles=roles,
        permissions=perms,
    )


@router.get("/status")
def auth_status(user: OptionalUserDep):
    return {
        "authenticated": user is not None,
        "setup_completed": _settings().setup_completed,
        "user": {"username": user.username, "id": user.id} if user else None,
    }


@router.post("/setup", response_model=CurrentUser, tags=["installer"])
def initial_setup(
    payload: UserCreate,
    request: Request,
    db: DbSession,
    auth: AuthService = Depends(get_auth_service),
):
    """Create the first administrator account and complete initial setup.

    Only available when no users exist yet and setup has not been completed.
    """
    settings = _settings()
    if settings.setup_completed or _is_initialized(db):
        raise ConflictError("Initial setup has already been completed.")

    admin_data = UserCreate(
        email=payload.email,
        username=payload.username,
        password=payload.password,
        display_name=payload.display_name,
        is_superuser=True,
    )
    users = UserService(hasher=get_container().password_hasher)
    users.seed_builtin_roles(db)
    admin = users.create_user(db, admin_data)
    sites = SiteService()
    sites.ensure_default_site(db)
    db.commit()

    # Log the new admin in immediately.
    auth.login(db, request, str(admin.email), payload.password)

    # Mark setup complete (persisted to the DB-backed settings via a flag file).
    _mark_setup_complete()

    roles = users.resolve_roles(db, admin, site_id=None)
    perms = users.resolve_permissions(db, admin, site_id=None)
    return CurrentUser(
        id=admin.id,
        email=admin.email,
        username=admin.username,
        display_name=admin.display_name,
        is_active=admin.is_active,
        is_superuser=admin.is_superuser,
        is_staff=admin.is_staff,
        last_login_at=admin.last_login_at,
        created_at=admin.created_at,
        roles=roles,
        permissions=perms,
    )


def _mark_setup_complete() -> None:
    """Persist setup-completed state via an env override + marker file.

    The settings layer reads ``POORIA_SETUP_COMPLETED``; we set it in-process and
    also write a marker the bootstrap reads on next start.
    """
    import os
    from pathlib import Path

    from app.core.config import PROJECT_ROOT, reset_settings

    os.environ["POORIA_SETUP_COMPLETED"] = "true"
    marker = Path(PROJECT_ROOT) / "storage" / ".setup_completed"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("1")
    reset_settings()
