"""Application entrypoint: builds and configures the FastAPI app.

Run with::

    uvicorn app.main:create_app --factory --reload

or via the ``pooria`` CLI / scripts.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app import __version__, models  # noqa: F401  (registers all tables)
from app.api.v1 import api_router, public_routers
from app.core.config import Settings, get_settings
from app.core.container import get_container
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger

logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(json_output=(settings.environment == "production"))
    container = get_container()
    logger.info("Starting %s v%s (%s)", settings.app_name, __version__, settings.environment)

    # Read persisted setup-completed marker so restarts preserve setup state.
    marker = Path(settings.storage_root) / ".setup_completed"
    if marker.exists():
        import os

        os.environ.setdefault("POORIA_SETUP_COMPLETED", "true")

    # In development, auto-create tables so the server is usable out of the box
    # without running migrations. Production deployments use Alembic.
    if settings.environment in ("development", "testing"):
        try:
            from app.database.base import Base

            Base.metadata.create_all(bind=container.session_factory.kw["bind"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not auto-create tables on startup: %s", exc)

    # Seed built-in roles into the database (idempotent) if DB is available.
    try:
        from app.database.session import session_scope
        from app.users.service import UserService

        with session_scope(container.session_factory) as db:
            UserService(hasher=container.password_hasher).seed_builtin_roles(db)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Skipping role seeding on startup: %s", exc)

    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the configured FastAPI application."""
    settings = settings or get_settings()
    if settings.environment == "production" and settings.secret_key.startswith("change-me"):
        raise RuntimeError("POORIA_SECRET_KEY must be set to a strong random value in production.")

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Independent modular content management system and visual website builder.",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # Middleware: sessions (signed cookie), then CORS.
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        session_cookie=settings.session_cookie_name,
        max_age=settings.session_max_age_seconds,
        https_only=settings.session_https_only,
        same_site="lax",
    )
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_exception_handlers(app)

    # API
    app.include_router(api_router)
    for pr in public_routers:
        app.include_router(pr)

    # Health & system endpoints (no auth).
    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/", tags=["system"])
    def root() -> dict[str, str]:
        return {"name": settings.app_name, "version": __version__, "docs": "/api/docs"}

    # Static assets (admin UI + builder) — mounted if the directory exists.
    assets_dir = Path(settings.storage_root)
    assets_dir.mkdir(parents=True, exist_ok=True)
    frontend_admin = Path(__file__).resolve().parent.parent.parent / "frontend" / "admin"
    if frontend_admin.exists():
        app.mount(
            "/admin/static",
            StaticFiles(directory=str(frontend_admin / "static")),
            name="admin-static",
        )

    # Mount the admin dashboard HTML routes (Jinja templates).
    try:
        from app.admin.routes import router as admin_router

        app.include_router(admin_router)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Admin UI not mounted: %s", exc)

    return app


# Note: this module exposes :func:`create_app` rather than a module-level ``app``
# instance to avoid import-time side effects (DB/engine creation) during tests.
# Run with ``uvicorn app.main:create_app --factory``.
