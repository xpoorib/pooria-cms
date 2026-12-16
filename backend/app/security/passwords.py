"""Argon2id password hashing wrapper.

Uses the ``argon2-cffi`` library (Argon2id, the recommended variant). Hashing
parameters are configurable via settings; verification is constant-time and
raises :class:`VerifyMismatchError` on mismatch.

We never store or log plaintext passwords. A ``needs_rehash`` helper supports
upgrading parameters over time.
"""

from __future__ import annotations

from argon2 import PasswordHasher as _Argon2PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.logging import get_logger

logger = get_logger("app.security.passwords")


class PasswordHasher:
    """Thin wrapper around :class:`argon2.PasswordHasher`."""

    def __init__(
        self,
        time_cost: int = 3,
        memory_cost: int = 65536,
        parallelism: int = 2,
    ) -> None:
        # argon2-cffi's PasswordHasher uses Argon2id by default (the
        # recommended variant); we only tune cost parameters here.
        self._hasher = _Argon2PasswordHasher(
            time_cost=time_cost,
            memory_cost=memory_cost,
            parallelism=parallelism,
        )

    def hash(self, password: str) -> str:
        """Return an Argon2id hash for ``password``."""
        if not password:
            raise ValueError("Password must not be empty")
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """Return True if ``password`` matches ``password_hash``.

        A deliberately constant-time comparison; any malformed hash or mismatch
        returns ``False`` rather than raising, to keep call sites simple.
        """
        if not password_hash or not password:
            return False
        try:
            self._hasher.verify(password_hash, password)
            return True
        except VerifyMismatchError:
            return False
        except InvalidHashError:
            logger.warning("Attempted to verify against an invalid hash format")
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        """Return True if the hash was produced with weaker parameters."""
        if not password_hash:
            return True
        try:
            return self._hasher.check_needs_rehash(password_hash)
        except InvalidHashError:
            return True
