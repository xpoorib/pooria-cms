"""Alembic environment for POORIA CMS.

Reads the database URL from the application settings and configures
``target_metadata`` to the full model registry so ``alembic revision
--autogenerate`` reflects every table (including those only reachable via
foreign keys, e.g. media_items).
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Ensure the backend package is importable when alembic runs from backend/.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import models  # noqa: F401,E402  (registers all tables)
from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.types import JSONB  # noqa: E402,F401  (rendered in migrations)

# Teach Alembic's autogenerator how to render our portable JSONB type so future
# migrations import it automatically instead of referencing an undefined name.
from alembic.autogenerate import renderers  # noqa: E402
from sqlalchemy.dialects.postgresql import JSONB as _PGJSONB  # noqa: E402


@renderers.renderers.register(JSONB)
def _render_jsonb(type_, object_, autogen_context):  # noqa: A002
    autogen_context.imports.add("import app.database.types")
    return "app.database.types.JSONB()"

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.resolved_database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=settings.is_sqlite,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
