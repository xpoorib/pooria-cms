"""Role-based access control: permission registry and helpers.

Permissions are namespaced strings (``resource.action``) such as ``pages.create``
or ``users.manage``. Roles bundle permissions; users are granted roles, optionally
scoped to a site for multi-tenant authorization.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Permission registry
# ---------------------------------------------------------------------------


class Permissions:
    """Catalogue of well-known permissions used across the CMS."""

    # Superuser bypass
    SUPERUSER = "*"

    # Users / roles
    USERS_VIEW = "users.view"
    USERS_MANAGE = "users.manage"
    ROLES_MANAGE = "roles.manage"

    # Sites
    SITES_VIEW = "sites.view"
    SITES_MANAGE = "sites.manage"

    # Content
    CONTENT_VIEW = "content.view"
    CONTENT_CREATE = "content.create"
    CONTENT_EDIT_OWN = "content.edit_own"
    CONTENT_EDIT_ANY = "content.edit_any"
    CONTENT_PUBLISH = "content.publish"
    CONTENT_DELETE = "content.delete"

    # Media
    MEDIA_VIEW = "media.view"
    MEDIA_MANAGE = "media.manage"

    # Themes & plugins
    THEMES_MANAGE = "themes.manage"
    PLUGINS_MANAGE = "plugins.manage"

    # Settings & system
    SETTINGS_MANAGE = "settings.manage"
    BACKUP_MANAGE = "backup.manage"

    # SEO
    SEO_MANAGE = "seo.manage"

    # Commerce
    COMMERCE_MANAGE = "commerce.manage"


@dataclass(frozen=True)
class RoleDefinition:
    """A static role template seeded at install time."""

    name: str
    label: str
    description: str
    permissions: frozenset[str]
    is_system: bool = True


# ---------------------------------------------------------------------------
# Built-in roles
# ---------------------------------------------------------------------------

BUILTIN_ROLES: tuple[RoleDefinition, ...] = (
    RoleDefinition(
        name="administrator",
        label="Administrator",
        description="Full access to all features and settings.",
        permissions=frozenset({Permissions.SUPERUSER}),
    ),
    RoleDefinition(
        name="editor",
        label="Editor",
        description="Manage all content and media for assigned sites.",
        permissions=frozenset(
            {
                Permissions.CONTENT_VIEW,
                Permissions.CONTENT_CREATE,
                Permissions.CONTENT_EDIT_ANY,
                Permissions.CONTENT_PUBLISH,
                Permissions.CONTENT_DELETE,
                Permissions.MEDIA_VIEW,
                Permissions.MEDIA_MANAGE,
                Permissions.SITES_VIEW,
            }
        ),
    ),
    RoleDefinition(
        name="author",
        label="Author",
        description="Create and edit own content; cannot publish or delete.",
        permissions=frozenset(
            {
                Permissions.CONTENT_VIEW,
                Permissions.CONTENT_CREATE,
                Permissions.CONTENT_EDIT_OWN,
                Permissions.MEDIA_VIEW,
                Permissions.MEDIA_MANAGE,
                Permissions.SITES_VIEW,
            }
        ),
    ),
    RoleDefinition(
        name="contributor",
        label="Contributor",
        description="Create draft content for review; cannot publish.",
        permissions=frozenset(
            {
                Permissions.CONTENT_VIEW,
                Permissions.CONTENT_CREATE,
                Permissions.CONTENT_EDIT_OWN,
                Permissions.SITES_VIEW,
            }
        ),
    ),
    RoleDefinition(
        name="subscriber",
        label="Subscriber",
        description="Read-only access; can manage their own profile.",
        permissions=frozenset({Permissions.SITES_VIEW}),
    ),
)

BUILTIN_ROLE_NAMES = {r.name for r in BUILTIN_ROLES}


def expand_permissions(permissions: frozenset[str]) -> frozenset[str]:
    """If the superuser permission ``*`` is present, expand to nothing — the
    authorization check short-circuits on ``*`` instead of enumerating.
    """
    return permissions
