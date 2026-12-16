"""Shared pytest fixtures.

Each test runs against a fresh in-memory SQLite database via a reset service
container, with built-in roles seeded. The ``client`` fixture yields a
FastAPI ``TestClient`` whose lifespan seeds roles and creates tables.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _set_test_env() -> None:
    os.environ["POORIA_ENVIRONMENT"] = "testing"
    os.environ["POORIA_DATABASE_URL"] = "sqlite:///:memory:"
    os.environ["POORIA_SETUP_COMPLETED"] = "false"
    # Clean up a persisted marker from a previous run if present.
    from app.core.config import PROJECT_ROOT

    marker = PROJECT_ROOT / "storage" / ".setup_completed"
    if marker.exists():
        marker.unlink()


@pytest.fixture(autouse=True)
def _env() -> Iterator[None]:
    """Ensure a clean test environment for every test."""
    _set_test_env()
    # Reset cached settings + container so each test starts clean.
    from app.core.config import reset_settings
    from app.core.container import reset_container

    reset_settings()
    reset_container()
    yield
    reset_container()


@pytest.fixture
def settings():
    from app.core.config import get_settings

    return get_settings()


@pytest.fixture
def app(settings) -> FastAPI:
    from app.core.container import get_container
    from app.database.base import Base
    from app.database.session import session_scope
    from app.main import create_app
    from app.users.service import UserService

    application = create_app(settings)
    container = get_container()
    # Use the SAME engine the app will use (the container's session factory
    # bind) so tables and requests hit one in-memory database.
    engine = container.session_factory.kw["bind"]
    Base.metadata.create_all(bind=engine)

    with session_scope(container.session_factory) as db:
        UserService(hasher=container.password_hasher).seed_builtin_roles(db)

    return application


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Higher-level helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def setup_admin(client) -> dict[str, Any]:
    """Run initial setup, returning the admin session state."""
    resp = client.post(
        "/api/v1/auth/setup",
        json={
            "email": "admin@pooria.dev",
            "username": "admin",
            "password": "S3curePass!",
            "display_name": "Admin User",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture
def authed_client(client, setup_admin) -> TestClient:
    """A client already logged in as the initial administrator."""
    # setup endpoint logs the admin in; the TestClient persists cookies.
    return client


@pytest.fixture
def default_site(authed_client) -> dict[str, Any]:
    """The default site created during setup."""
    resp = authed_client.get("/api/v1/sites")
    assert resp.status_code == 200, resp.text
    sites = resp.json()
    assert sites, "Expected a default site after setup"
    return sites[0]
