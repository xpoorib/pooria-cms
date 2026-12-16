# Architecture

POORIA CMS is a **modular monolith**: a single deployable process with strict
module boundaries. Each module owns its models, schemas, service, and router,
and depends only on Core + other modules' public service interfaces.

## Module responsibilities

| Module | Responsibility |
|---|---|
| `core` | Configuration, service container (DI), event dispatcher, hook registry, logging, exception hierarchy. Core never depends on business modules. |
| `database` | Declarative base, naming convention, `IntPK`/`TimestampMixin`, portable `JSONB`, engine/session factories. |
| `security` | Argon2 hashing, session/auth service, RBAC permission catalogue, FastAPI dependencies (`get_db`, `get_current_user`, `require_permission`). |
| `users` | User/Role/Permission/UserRole models, user & role service, auth schemas. |
| `sites` | Site & Domain models, multi-site service, default-site bootstrap, domain routing. |
| `content` | Content (page/post/custom), Revision, Category, Tag models; content service with revisions, taxonomy, slug generation, publish checks. |
| `page_builder` | Validated node-tree schema, component registry, safe HTML renderer. |
| `media` | MediaItem model, validated uploads, library, metadata. |
| `storage` | Pluggable `StorageBackend` interface + `LocalStorage`. |
| `api/v1` | Versioned REST routers aggregating all resource groups. |
| `admin` | Server-rendered dashboard (Jinja2) backed by the REST API. |
| `themes`/`plugins`/`seo`/`commerce`/`localization` | Extension points — scaffolded, on the roadmap. |

## Request lifecycle

1. Starlette middleware: signed session cookie → CORS.
2. Exception handlers registered for the domain error hierarchy.
3. Router dispatch to an endpoint under `/api/v1` (or an `/admin` HTML route).
4. Dependencies resolve: `DbSession` (request-scoped session from the container),
   `get_current_user` (reads session → loads User), `require_permission(...)`
   (resolves effective permissions, optionally site-scoped).
5. Endpoint calls a service with the DB session + user; service raises domain
   errors (`NotFoundError`, `ConflictError`, `ValidationError`, …) which the
   handlers translate to JSON.

## Data model (summary)

- `sites` 1—* `domains`, `sites` 1—* `content`/`categories`/`tags`/`media_items`.
- `users` *—* `roles` via `user_roles` (with optional `site_id` for tenancy).
- `roles` *—* `permissions` via `role_permissions`.
- `content` *—* `revisions` (versioned JSON snapshots); `content` *—* `tags`.
- `page_documents` 1—1 `content` (the page) storing the versioned builder JSON.
- Flexible data (page builder docs, settings, meta, snapshots) uses `JSONB`
  (PostgreSQL) / `JSON` (SQLite) via the portable `JSONB` column type.

## Extensibility

The event dispatcher (`subscribe`/`dispatch`) and hook registry
(`register`/`apply`) are the integration points that the theme and plugin
engines will use to alter rendering and content without modifying Core.

## Concurrency & transactions

Services operate within a `Session` provided by the dependency; endpoints call
`db.commit()` after successful mutations and the session closes in the
`get_db` finally block. Rollback happens on exception. No global mutable
request state is shared across requests.
