"""Engine and session factory management.

Supports both SQLite (default, file or in-memory) and PostgreSQL. Connection
arguments and pool options are chosen based on the dialect so SQLite doesn't
get a QueuePool (which breaks cross-thread use) and gets check_same_thread
disabled for the FastAPI request lifecycle.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.logging import get_logger
from app.database.base import Base

logger = get_logger("app.database")


def build_engine(settings: Settings) -> Engine:
    """Build a SQLAlchemy engine configured for the configured database URL."""
    url = settings.resolved_database_url
    connect_args: dict[str, object] = {}
    pool_kwargs: dict[str, object] = {}

    if settings.is_sqlite:
        connect_args["check_same_thread"] = False
        # SQLite ignores pool options; use a StaticPool for in-memory DBs so the
        # single connection is shared across sessions within one process.
        if ":memory:" in url:
            from sqlalchemy.pool import StaticPool

            pool_kwargs = {"poolclass": StaticPool}
    elif settings.is_postgres:
        pool_kwargs = {
            "pool_size": settings.db_pool_size,
            "max_overflow": settings.db_max_overflow,
            "pool_pre_ping": True,
        }

    engine = create_engine(
        url,
        echo=settings.db_echo,
        future=True,
        connect_args=connect_args,
        **pool_kwargs,
    )
    logger.info("Database engine created for %s", "sqlite" if settings.is_sqlite else "postgres")
    return engine


def build_session_factory(settings: Settings) -> sessionmaker[Session]:
    """Build a ``sessionmaker`` bound to a fresh engine.

    The engine is cached on the returned callable under ``.kw["bind"]`` for
    introspection; callers needing the engine directly should use
    :func:`build_engine`.
    """
    engine = build_engine(settings)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def create_all(settings: Settings) -> None:
    """Create all tables from the current metadata (dev/test bootstrap)."""
    engine = build_engine(settings)
    Base.metadata.create_all(bind=engine)
    logger.info("Created all tables for %s", settings.resolved_database_url)


def drop_all(settings: Settings) -> None:
    """Drop all tables (test teardown)."""
    engine = build_engine(settings)
    Base.metadata.drop_all(bind=engine)


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Context manager that yields a session and commits/rolls back.

    Usage::

        with session_scope(container.session_factory) as db:
            ...
    """
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
