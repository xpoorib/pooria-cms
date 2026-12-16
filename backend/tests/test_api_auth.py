"""API integration tests: authentication and initial setup flow."""

from __future__ import annotations


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_auth_status_before_setup(client):
    resp = client.get("/api/v1/auth/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["authenticated"] is False
    assert body["setup_completed"] is False


def test_setup_creates_admin_and_logs_in(client):
    resp = client.post(
        "/api/v1/auth/setup",
        json={
            "email": "admin@pooria.dev",
            "username": "admin",
            "password": "S3curePass!",
            "display_name": "Admin",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["username"] == "admin"
    assert body["is_superuser"] is True
    assert "*" in body["permissions"]


def test_setup_cannot_be_run_twice(client):
    payload = {
        "email": "admin@pooria.dev",
        "username": "admin",
        "password": "S3curePass!",
    }
    first = client.post("/api/v1/auth/setup", json=payload)
    assert first.status_code == 200
    second = client.post("/api/v1/auth/setup", json=payload)
    assert second.status_code == 409


def test_login_with_correct_credentials(client):
    client.post(
        "/api/v1/auth/setup",
        json={"email": "admin@pooria.dev", "username": "admin", "password": "S3curePass!"},
    )
    # Use a fresh client (logout) to test login.
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pooria.dev", "password": "S3curePass!"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["username"] == "admin"


def test_login_with_wrong_password(client):
    client.post(
        "/api/v1/auth/setup",
        json={"email": "admin@pooria.dev", "username": "admin", "password": "S3curePass!"},
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pooria.dev", "password": "WrongPass!"},
    )
    assert resp.status_code == 401


def test_login_before_setup_rejected(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@pooria.dev", "password": "S3curePass!"},
    )
    # No users exist and setup not complete -> setup_required.
    assert resp.status_code == 409


def test_me_requires_auth(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_after_login(authed_client):
    resp = authed_client.get("/api/v1/auth/me")
    assert resp.status_code == 200
    assert resp.json()["username"] == "admin"


def test_logout_clears_session(authed_client):
    assert authed_client.get("/api/v1/auth/me").status_code == 200
    authed_client.post("/api/v1/auth/logout")
    assert authed_client.get("/api/v1/auth/me").status_code == 401


def test_setup_short_password_rejected(client):
    resp = client.post(
        "/api/v1/auth/setup",
        json={"email": "admin@pooria.dev", "username": "admin", "password": "short"},
    )
    assert resp.status_code == 422
