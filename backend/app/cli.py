"""POORIA CMS management CLI.

Usage::

    python -m app.cli <command> [options]

Commands:
    init-db       Create tables (dev) / run migrations and seed built-in roles.
    create-admin  Create an administrator account (interactive).
    serve         Run the development server.

This is a thin convenience layer over the application bootstrap and Alembic.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

# Ensure backend/ is on sys.path when invoked as ``python -m app.cli``.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def cmd_init_db(args: argparse.Namespace) -> int:
    from app import models  # noqa: F401  (registers all tables in metadata)
    from app.core.config import get_settings
    from app.core.container import get_container
    from app.database.base import Base
    from app.database.session import session_scope
    from app.users.service import UserService

    settings = get_settings()
    container = get_container()
    engine = container.session_factory.kw["bind"]
    Base.metadata.create_all(bind=engine)
    with session_scope(container.session_factory) as db:
        UserService(hasher=container.password_hasher).seed_builtin_roles(db)
    from app.sites.service import SiteService

    with session_scope(container.session_factory) as db:
        SiteService().ensure_default_site(db)
    print(f"✓ Database initialized at {settings.resolved_database_url}")
    print("✓ Built-in roles and default site seeded.")
    return 0


def cmd_create_admin(args: argparse.Namespace) -> int:
    from app import models  # noqa: F401  (registers all tables)
    from app.core.container import get_container
    from app.database.session import session_scope
    from app.users.schemas import UserCreate
    from app.users.service import UserService

    email = args.email or input("Admin email: ").strip()
    username = args.username or input("Admin username: ").strip()
    password = args.password or getpass.getpass("Admin password (min 8): ").strip()
    if len(password) < 8:
        print("Password must be at least 8 characters.", file=sys.stderr)
        return 1

    container = get_container()
    with session_scope(container.session_factory) as db:
        users = UserService(hasher=container.password_hasher)
        users.seed_builtin_roles(db)
        user = users.create_user(
            db, UserCreate(email=email, username=username, password=password, is_superuser=True)
        )
        print(f"✓ Administrator created: {user.username} ({user.email})")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
        app_dir=str(Path(__file__).resolve().parent.parent),
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pooria", description="POORIA CMS management CLI.")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Create tables and seed roles.").set_defaults(func=cmd_init_db)

    ca = sub.add_parser("create-admin", help="Create an administrator account.")
    ca.add_argument("--email")
    ca.add_argument("--username")
    ca.add_argument("--password")
    ca.set_defaults(func=cmd_create_admin)

    s = sub.add_parser("serve", help="Run the development server.")
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--reload", action="store_true")
    s.set_defaults(func=cmd_serve)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
