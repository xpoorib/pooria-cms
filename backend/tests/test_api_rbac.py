"""API integration tests: role-based access control and authorization."""

from __future__ import annotations


def _create_user_via_admin(authed_client, username, role=None):
    payload = {
        "email": f"{username}@pooria.dev",
        "username": username,
        "password": "S3curePass!",
    }
    if role:
        payload["role"] = role
    resp = authed_client.post("/api/v1/users", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _login_as(client, email, password="S3curePass!"):
    # Log out first to avoid session confusion on the same client.
    client.post("/api/v1/auth/logout")
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_unauthenticated_request_is_rejected(client):
    resp = client.get("/api/v1/users")
    assert resp.status_code == 401


def test_author_create_permission_denied_for_subscriber(authed_client, default_site):
    # Create a subscriber user.
    _create_user_via_admin(authed_client, "reader", role="subscriber")
    _login_as(authed_client, "reader@pooria.dev")
    resp = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "X"},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 403


def test_author_can_create_draft(authed_client, default_site):
    _create_user_via_admin(authed_client, "writer", role="author")
    _login_as(authed_client, "writer@pooria.dev")
    resp = authed_client.post(
        "/api/v1/content",
        json={
            "site_id": default_site["id"],
            "type": "post",
            "title": "Author Post",
            "status": "draft",
        },
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["status"] == "draft"


def test_author_cannot_publish(authed_client, default_site):
    _create_user_via_admin(authed_client, "writer2", role="author")
    _login_as(authed_client, "writer2@pooria.dev")
    resp = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "T", "status": "published"},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 403


def test_editor_can_publish(authed_client, default_site):
    _create_user_via_admin(authed_client, "editor1", role="editor")
    _login_as(authed_client, "editor1@pooria.dev")
    resp = authed_client.post(
        "/api/v1/content",
        json={
            "site_id": default_site["id"],
            "type": "post",
            "title": "Editor Post",
            "status": "published",
        },
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["status"] == "published"


def test_superuser_has_full_access(authed_client):
    # authed_client is the admin (superuser).
    resp = authed_client.get("/api/v1/users")
    assert resp.status_code == 200


def test_non_admin_cannot_list_users(authed_client):
    _create_user_via_admin(authed_client, "reader2", role="subscriber")
    _login_as(authed_client, "reader2@pooria.dev")
    resp = authed_client.get("/api/v1/users")
    # subscribers only have sites.view; users.view not granted -> 403
    assert resp.status_code == 403


def test_user_cannot_delete_self(authed_client):
    admin = authed_client.get("/api/v1/auth/me").json()
    resp = authed_client.delete(f"/api/v1/users/{admin['id']}")
    assert resp.status_code == 400
