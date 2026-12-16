"""Portable column types.

``JSONB`` is preferred on PostgreSQL for flexible/document-style data (page
builder documents, theme/plugin settings, custom fields). On SQLite we fall back
to plain ``JSON``. This type lets models declare a single column that adapts to
the dialect at DDL time.
"""

from __future__ import annotations

from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator


class JSONB(TypeDecorator):
    """JSONB on PostgreSQL, JSON elsewhere.

    ``impl`` is set dynamically per-dialect in ``load_dialect_impl`` so the same
    model file works against both databases.
    """

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):  # type: ignore[override]
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB_PG())
        return dialect.type_descriptor(JSON())


# Imported lazily to avoid requiring psycopg at import time on non-PG setups.
from sqlalchemy.dialects.postgresql import JSONB as JSONB_PG  # noqa: E402

__all__ = ["JSONB"]
