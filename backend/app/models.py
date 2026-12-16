"""Central model registration.

Importing this module ensures every ORM model is loaded and its table is
registered in ``Base.metadata`` so that ``Base.metadata.create_all()`` and
Alembic autogenerate see the full schema. Without this, models referenced only
via foreign keys (e.g. ``media_items``) would not be present in the metadata.
"""

from __future__ import annotations

from app.content.models import Category, Content, Revision, Tag, content_tags  # noqa: F401
from app.media.models import MediaItem  # noqa: F401
from app.page_builder.models import PageDocument  # noqa: F401
from app.sites.models import Domain, Site  # noqa: F401
from app.users.models import (  # noqa: F401
    Permission,
    Role,
    User,
    UserRole,
    role_permissions,
)

__all__ = [
    "Category",
    "Content",
    "Revision",
    "Tag",
    "content_tags",
    "MediaItem",
    "PageDocument",
    "Domain",
    "Site",
    "Permission",
    "Role",
    "User",
    "UserRole",
    "role_permissions",
]
