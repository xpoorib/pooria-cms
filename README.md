# POORIA CMS

**An independent, modular content management system and visual website builder.**

POORIA CMS is a from-scratch CMS built on Python/FastAPI, SQLAlchemy 2.x, and a
typed Pydantic layer. It is **not** a WordPress theme, plugin, fork, or wrapper
around another CMS — it owns its backend, database models, page builder, theme
and plugin interfaces, multi-site architecture, authentication, REST API, and
administration dashboard.

> Status: **Alpha.** The core kernel, CMS content engine, RBAC + authentication,
> multi-site foundation, visual page builder, media library, and a versioned
> REST API are implemented and covered by automated tests. Commerce, the theme
> engine, and the plugin engine are scaffolded as extension points. Do **not**
> claim parity with established platforms until the remaining roadmap ships.

---

## Highlights

- **Modular monolith** with strict boundaries: Core, Content, Page Builder,
  Users/Security, Sites, Media, SEO, Themes, Plugins, Commerce, Localization.
- **Argon2id** password hashing, signed-cookie sessions, fine-grained RBAC with
  site-scoped (multi-tenant) permissions.
- **Versioned REST API** at `/api/v1/` with OpenAPI docs, consistent error
  envelopes, pagination, and per-endpoint authorization.
- **Visual page builder** storing validated, versioned JSON documents, rendered
  by a **strictly allowlisted renderer** that cannot execute scripts from
  untrusted page data.
- **Portable database layer**: PostgreSQL (JSONB) for production, SQLite for
  local/dev, with Alembic migrations.
- **Persian as a first-class language**: slugification preserves Unicode, RTL
  layout support, and a translation-ready admin.
- **First-run installer** that creates the administrator account and default site.

---

## Quick start

```bash
# 1. Create a virtual environment and install
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# 2. (Optional) configure the environment
cp .env.example .env       # edit POORIA_SECRET_KEY and DB URL as needed

# 3. Initialize the database (creates tables + seeds roles + default site)
.venv/bin/python -m app.cli init-db     # run from backend/, or use scripts/dev.sh

# 4. Run the dev server
scripts/dev.sh                          # or: .venv/bin/uvicorn app.main:create_app --factory --app-dir backend --host 0.0.0.0
```

Then open:

- **Admin UI / installer:** http://localhost:8000/admin/setup (first run) →
  creates your admin account, then http://localhost:8000/admin
- **API docs:** http://localhost:8000/api/docs
- **Health:** http://localhost:8000/health

> On first run with a fresh database the dev server auto-creates tables and
> seeds the built-in roles. For production, run Alembic migrations instead.

### Create an admin from the CLI

```bash
.venv/bin/python -m app.cli create-admin --email you@example.com --username admin --password "YourStrongPass!"
```

---

## Architecture

```
pooria-cms/
├── backend/
│   ├── app/
│   │   ├── core/          # config, container, events, hooks, logging, exceptions
│   │   ├── api/v1/        # versioned REST API routers
│   │   ├── database/      # declarative base, sessions, portable JSONB type
│   │   ├── security/      # Argon2, sessions, RBAC, FastAPI dependencies
│   │   ├── users/         # users, roles, permissions, auth
│   │   ├── sites/         # multi-site + domain routing
│   │   ├── content/       # pages/posts, revisions, taxonomy
│   │   ├── page_builder/  # validated schema, registry, safe renderer
│   │   ├── media/         # uploads, library, metadata
│   │   ├── storage/       # pluggable file backend (LocalStorage)
│   │   ├── admin/         # server-rendered dashboard (Jinja2 + JS)
│   │   ├── themes/        # theme engine (extension point)
│   │   ├── plugins/       # plugin engine (extension point)
│   │   ├── seo/ commerce/ localization/
│   │   ├── main.py        # FastAPI bootstrap + lifespan
│   │   ├── cli.py         # management CLI
│   │   └── models.py      # central model registry
│   ├── migrations/        # Alembic
│   └── tests/             # pytest (94 tests)
├── frontend/admin/        # admin static assets (CSS/JS)
├── themes/ plugins/ modules/ storage/ installer/ scripts/ docs/ config/
├── pyproject.toml  alembic.ini (in backend/)  README.md  CHANGELOG.md  LICENSE
```

See [`docs/architecture.md`](docs/architecture.md) for the module responsibilities
and data model.

---

## The REST API

Base path: `/api/v1/`. Resource groups implemented: **auth, sites, domains,
users, roles, content, taxonomy, page-builder, media**. All write endpoints
require authentication and the relevant permission.

Example — create and publish a page:

```bash
# authenticate (cookie session)
curl -c c.txt -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@pooria.dev","password":"S3curePass!"}'

# create a page on site 1
curl -b c.txt -X POST "http://localhost:8000/api/v1/content?site_id=1" \
  -H "Content-Type: application/json" \
  -d '{"site_id":1,"type":"page","title":"About","status":"published"}'
```

Errors use a consistent envelope:

```json
{ "error": { "code": "forbidden", "message": "Missing required permission: content.publish" } }
```

Full interactive docs are available at `/api/docs`.

---

## Security model

- **Passwords:** Argon2id via `argon2-cffi`; parameters tunable, `needs_rehash`
  supported for parameter upgrades.
- **Sessions:** Starlette signed-cookie sessions keyed by `POORIA_SECRET_KEY`.
- **Authorization:** Role-based, with site-scoped assignments for multi-tenancy.
  Superusers bypass via `*`; every protected dependency calls
  `require_permission(...)`.
- **Page builder:** The renderer is the **only** path from builder JSON to HTML.
  All text is HTML-escaped, attributes are allowlisted, inline styles reject
  control characters, and `javascript:`/`data:` URLs are blocked. The `html`
  component renders as **escaped text**, never raw markup.
- **Uploads:** Extension allowlist, size limit, generated filenames (never the
  user's name on disk), and storage confined to its root (no traversal).

See [`docs/security.md`](docs/security.md).

---

## Testing

```bash
.venv/bin/pytest            # 94 tests against in-memory SQLite
.venv/bin/ruff check .      # lint
.venv/bin/ruff format .     # format
```

Tests cover core utilities, the Argon2 hasher, page-builder schema validation
and renderer safety (XSS), the full auth/RBAC flow, content CRUD + revisions,
taxonomy, sites/domains, users/roles, media uploads/serving, and builder
document persistence.

---

## Roadmap

This release implements Phases 1–3 and substantial parts of 5–6 of the project
roadmap. Remaining work:

- Theme engine: manifest validation, template hierarchy, activation workflow.
- Plugin engine: trusted-plugin policy, lifecycle, integrity checks.
- SEO engine: sitemaps, robots, redirects, structured data.
- Commerce module: products, orders, inventory.
- Public site rendering + theme template resolution.
- Backup/restore, audit logging, Redis cache integration.

---

## License

MIT — see [`LICENSE`](LICENSE).
