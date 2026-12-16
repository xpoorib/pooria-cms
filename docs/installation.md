# Installation

## Requirements

- Python 3.11+ (3.12 recommended)
- PostgreSQL 14+ for production (SQLite works for local/dev)
- (Optional) Redis for caching

## Local development (SQLite)

```bash
git clone https://github.com/xpoorib/pooria-cms.git
cd pooria-cms

python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

cp .env.example .env            # optional; defaults target SQLite at storage/pooria.db

# Initialize DB, seed roles, create the default site
.venv/bin/python -m app.cli init-db

# Create your administrator account (or use the web installer at /admin/setup)
.venv/bin/python -m app.cli create-admin

# Run
scripts/dev.sh
```

Open http://localhost:8000/admin and sign in.

## Production (PostgreSQL)

```bash
pip install -e ".[postgres]"

export POORIA_ENVIRONMENT=production
export POORIA_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export POORIA_DATABASE_URL="postgresql+psycopg://user:pass@dbhost:5432/pooria"
export POORIA_SESSION_HTTPS_ONLY=true

# Apply migrations (do NOT rely on auto-create in production)
cd backend && alembic upgrade head && cd ..

python -m app.cli create-admin
uvicorn app.main:create_app --factory --app-dir backend --host 0.0.0.0 --port 8000
```

Behind a reverse proxy, terminate TLS and set `POORIA_CORS_ORIGINS` to your
trusted origins.

## Configuration reference

All settings are environment variables prefixed `POORIA_` (see `.env.example`):

| Variable | Default | Notes |
|---|---|---|
| `POORIA_ENVIRONMENT` | `development` | `production` enforces a real secret key. |
| `POORIA_SECRET_KEY` | placeholder | **Required in production.** |
| `POORIA_DATABASE_URL` | SQLite file | `postgresql+psycopg://…` for Postgres. |
| `POORIA_STORAGE_ROOT` | `storage` | File storage root. |
| `POORIA_MEDIA_UPLOAD_MAX_BYTES` | 25 MiB | Upload size cap. |
| `POORIA_ALLOWED_UPLOAD_EXTENSIONS` | … | Comma-separated allowlist. |
| `POORIA_DEFAULT_LOCALE` | `en` | `fa` for Persian. |
| `POORIA_CORS_ORIGINS` | empty | Comma-separated origins. |
