"""FastAPI security dependencies: DB session, current user, permission checks.

These are the reusable dependencies that routers depend on:

* :func:`get_db` — yields a request-scoped DB session from the container.
* :func:`get_current_user` — resolves the authenticated user or raises 401.
* :func:`get_current_user_optional` — returns the user or None.
* :func:`require_permission(...)` — factory returning a dependency that enforces
  a permission (optionally site-scoped).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.container import get_container
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.security.rbac import Permissions
from app.security.sessions import AuthService
from app.users.models import User
from app.users.service import UserService


def get_db() -> Session:
    """Yield a request-scoped database session."""
    container = get_container()
    session_factory = container.session_factory
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def get_user_service() -> UserService:
    return UserService(hasher=get_container().password_hasher)


def get_auth_service() -> AuthService:
    return AuthService(user_service=get_user_service())


def get_current_user_optional(
    request: Request, db: DbSession, auth: Annotated[AuthService, Depends(get_auth_service)]
) -> User | None:
    return auth.authenticate(db, request)


def get_current_user(user: Annotated[User | None, Depends(get_current_user_optional)]) -> User:
    if user is None:
        raise AuthenticationError("Authentication is required.")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
OptionalUserDep = Annotated[User | None, Depends(get_current_user_optional)]


def _resolve_site_id(request: Request) -> int | None:
    """Resolve the active site id from the request (query param or path)."""
    site_id = request.query_params.get("site_id")
    if site_id is not None:
        try:
            return int(site_id)
        except ValueError:
            return None
    # Allow routers to stash it on request.state.
    return getattr(request.state, "site_id", None)


def require_permission(permission: str, *, require_site: bool = False) -> Callable[..., User]:
    """Return a dependency that requires ``permission``.

    When ``require_site`` is True, the active site id is resolved from the
    request and the permission is evaluated against that site's scope; this is
    the multi-tenant authorization boundary.
    """

    def _checker(
        request: Request,
        db: DbSession,
        user: CurrentUserDep,
    ) -> User:
        site_id = _resolve_site_id(request) if require_site else None
        users = get_user_service()
        perms = set(users.resolve_permissions(db, user, site_id))
        if Permissions.SUPERUSER in perms:
            return user
        if permission not in perms:
            raise AuthorizationError(f"Missing required permission: {permission}")
        return user

    return _checker


def check_permission(db: Session, user: User, permission: str, site_id: int | None = None) -> bool:
    """Return True if ``user`` has ``permission`` (superusers always pass)."""
    users = get_user_service()
    perms = set(users.resolve_permissions(db, user, site_id))
    return Permissions.SUPERUSER in perms or permission in perms


def require_permission_or_raise(
    db: Session, user: User, permission: str, site_id: int | None = None
) -> None:
    """Raise AuthorizationError unless ``user`` has ``permission``."""
    if not check_permission(db, user, permission, site_id):
        raise AuthorizationError(f"Missing required permission: {permission}")
