"""Dependency injection / service container.

A minimal, explicit service container. Core services (settings, db session
factory, event dispatcher, hook registry, password hasher, services) are
instantiated once and shared across requests.

The container is process-singleton accessible via :func:`get_container`, which
the FastAPI dependency functions use. This keeps wiring explicit and testable
while avoiding hidden global state in request handlers.
"""

from __future__ import annotations

from collections.abc import Callable
from threading import Lock
from typing import Any

from app.core.config import Settings, get_settings
from app.core.events import EventDispatcher
from app.core.hooks import HookRegistry
from app.core.logging import get_logger

logger = get_logger("app.container")


class ServiceContainer:
    """Singleton-ish container holding shared application services."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.events = EventDispatcher()
        self.hooks = HookRegistry()
        self._factories: dict[str, Callable[[], Any]] = {}
        self._instances: dict[str, Any] = {}
        self._lock = Lock()

        # Lazily import to avoid circular imports at module load time.
        self._register("db_session_factory", lambda: self._build_session_factory())
        self._register("password_hasher", lambda: self._build_password_hasher())

    # -- registration -----------------------------------------------------
    def _register(self, name: str, factory: Callable[[], Any]) -> None:
        self._factories[name] = factory

    def register_service(self, name: str, factory: Callable[[], Any]) -> None:
        """Register an additional lazy service (used by modules/plugins)."""
        with self._lock:
            self._factories[name] = factory
            self._instances.pop(name, None)

    def get(self, name: str) -> Any:
        """Resolve a service by name, instantiating lazily and caching it."""
        if name in self._instances:
            return self._instances[name]
        with self._lock:
            # Double-checked locking.
            if name in self._instances:
                return self._instances[name]
            if name not in self._factories:
                raise KeyError(f"No service registered for {name!r}")
            instance = self._factories[name]()
            self._instances[name] = instance
            return instance

    def reset(self) -> None:
        """Drop all cached instances (used by tests)."""
        with self._lock:
            self._instances.clear()

    # -- builders ---------------------------------------------------------
    def _build_session_factory(self):
        from app.database.session import build_session_factory

        return build_session_factory(self.settings)

    def _build_password_hasher(self):
        from app.security.passwords import PasswordHasher

        return PasswordHasher(
            time_cost=self.settings.argon2_time_cost,
            memory_cost=self.settings.argon2_memory_cost,
            parallelism=self.settings.argon2_parallelism,
        )

    # -- convenience accessors -------------------------------------------
    @property
    def session_factory(self):
        return self.get("db_session_factory")

    @property
    def password_hasher(self):
        return self.get("password_hasher")


_container: ServiceContainer | None = None
_container_lock = Lock()


def get_container() -> ServiceContainer:
    """Return the process-wide :class:`ServiceContainer`."""
    global _container
    if _container is None:
        with _container_lock:
            if _container is None:
                _container = ServiceContainer()
    return _container


def init_container(settings: Settings | None = None) -> ServiceContainer:
    """(Re)initialize the container, e.g. for tests with custom settings."""
    global _container
    with _container_lock:
        _container = ServiceContainer(settings=settings)
    return _container


def reset_container() -> None:
    """Reset the global container and its cached services."""
    global _container
    with _container_lock:
        if _container is not None:
            _container.reset()
        _container = None
