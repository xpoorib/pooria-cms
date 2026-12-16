"""Authentication service: login, logout, session management.

Sessions are backed by Starlette's signed-cookie ``SessionMiddleware`` (keyed by
the configured secret). This service only reads/writes the session dict; the
middleware handles signing and cookie attributes.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, SetupRequiredError
from app.core.logging import get_logger
from app.users.models import User
from app.users.service import UserService

logger = get_logger("app.security.sessions")

SESSION_USER_KEY = "_user_id"


class AuthService:
    """Login/logout against the session."""

    def __init__(self, user_service: UserService | None = None) -> None:
        self.users = user_service or UserService()

    def login(self, db: Session, request: Request, email: str, password: str) -> User:
        user = self.users.get_user_by_email(db, email)
        if user is None or not self.users.verify_password(user, password):
            # Same error for bad email vs bad password to avoid enumeration.
            raise AuthenticationError("Invalid email or password.")
        if not user.is_active:
            raise AuthenticationError("This account has been deactivated.")
        self.users.touch_login(db, user)
        db.commit()
        request.session[SESSION_USER_KEY] = user.id
        logger.info("User %r logged in", user.username)
        return user

    def logout(self, request: Request) -> None:
        request.session.clear()
        logger.info("User logged out")

    def current_user_id(self, request: Request) -> int | None:
        session: dict[str, Any] = request.session
        raw = session.get(SESSION_USER_KEY)
        if raw is None:
            return None
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    def authenticate(self, db: Session, request: Request) -> User | None:
        """Return the current user or None (does not raise)."""
        user_id = self.current_user_id(request)
        if user_id is None:
            return None
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            return None
        return user


# Setup-gate helper used by the installer/admin create endpoints.
def ensure_setup_allowed(request: Request, *, allow_when_setup_required: bool = False) -> None:
    """Raise SetupRequiredError when initial setup is already complete.

    Used by the create-admin endpoint so it can only run before setup completes.
    """
    from app.core.config import get_settings

    settings = get_settings()
    if settings.setup_completed and not allow_when_setup_required:
        raise SetupRequiredError("Initial setup has already been completed.")
