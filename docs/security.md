# Security

POORIA CMS follows OWASP guidance for the threats relevant to a self-hosted CMS.

## Authentication

- **Passwords** are hashed with **Argon2id** (`argon2-cffi`). Cost parameters
  are configurable via `POORIA_ARGON2_TIME_COST` / `_MEMORY_COST` / `_PARALLELISM`.
  `needs_rehash()` detects hashes made with weaker parameters so they can be
  upgraded on next login.
- **Sessions** are Starlette signed-cookie sessions (`itsdangerous`) keyed by
  `POORIA_SECRET_KEY`. The secret **must** be set to a strong random value in
  production — the app refuses to start in `production` mode with the default
  placeholder.
- The login endpoint returns the same error for a bad email and a bad password
  to avoid account enumeration.

## Authorization (RBAC)

- Five built-in roles seeded at install: administrator (`*`), editor, author,
  contributor, subscriber. Custom roles can be created via the API.
- Permissions are namespaced (`resource.action`). Every protected endpoint uses
  `require_permission(permission, require_site=…)`; superusers short-circuit.
- Role assignments are **site-scoped**: a user may be an editor on one site and
  a subscriber on another. `resolve_permissions(user, site_id)` unions global
  and site-specific roles.
- The publish action (`content.publish`) is enforced separately from create —
  authors can draft but not publish.

## Page builder (XSS boundary)

The renderer is the **single** path from builder JSON to HTML and is strictly
allowlisted:

- All text content is HTML-escaped.
- Only known attributes per element are emitted.
- Inline styles are produced by `NodeStyle.to_css`, which rejects any value
  containing `; ! } { < >` (preventing CSS injection).
- URL-bearing components (button, image) accept only `http(s)`, `mailto:`,
  root-relative, and anchor URLs. `javascript:`, `data:`, `file:` are dropped.
- The `html` component renders its content as **escaped text**, never raw HTML.
- Unknown node types and invalid props are skipped (defensive), never executed.

## File uploads

- Extension allowlist (`POORIA_ALLOWED_UPLOAD_EXTENSIONS`) and a size cap
  (`POORIA_MEDIA_UPLOAD_MAX_BYTES`).
- The on-disk filename is a generated token (`secrets.token_hex`); the user's
  original name is stored only as metadata.
- Storage paths are confined to `storage_root` via `LocalStorage._safe`, which
  resolves and rejects any path that escapes the root.

## Production hardening checklist

- Set `POORIA_ENVIRONMENT=production` and a strong `POORIA_SECRET_KEY`.
- Use PostgreSQL (set `POORIA_DATABASE_URL`); run `alembic upgrade head`.
- Set `POORIA_SESSION_HTTPS_ONLY=true` and terminate TLS at the proxy.
- Run `POORIA_CORS_ORIGINS` only to trusted front-end origins.
- Treat installed Python plugins as **trusted** code (the plugin engine will
  enforce a documented trusted-plugin policy; see roadmap).
