"""API integration tests: users, roles, and role assignments."""

from __future__ import annotations


def test_list_roles_seeded(authed_client):
    resp = authed_client.get("/api/v1/roles")
    assert resp.status_code == 200
    names = {r["name"] for r in resp.json()}
    assert {"administrator", "editor", "author", "contributor", "subscriber"} <= names


def test_create_and_list_users(authed_client):
    resp = authed_client.post(
        "/api/v1/users",
        json={
            "email": "alice@pooria.dev",
            "username": "alice",
            "password": "S3curePass!",
            "role": "editor",
        },
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["username"] == "alice"

    listing = authed_client.get("/api/v1/users").json()
    assert any(u["username"] == "alice" for u in listing)


def test_duplicate_email_conflict(authed_client):
    payload = {
        "email": "dup@pooria.dev",
        "username": "dup1",
        "password": "S3curePass!",
    }
    authed_client.post("/api/v1/users", json=payload)
    payload["username"] = "dup2"
    resp = authed_client.post("/api/v1/users", json=payload)
    assert resp.status_code == 409


def test_update_user(authed_client):
    create = authed_client.post(
        "/api/v1/users",
        json={"email": "bob@pooria.dev", "username": "bob", "password": "S3curePass!"},
    )
    uid = create.json()["id"]
    resp = authed_client.patch(f"/api/v1/users/{uid}", json={"display_name": "Bob the Builder"})
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "Bob the Builder"


def test_assign_and_revoke_role(authed_client, default_site):
    create = authed_client.post(
        "/api/v1/users",
        json={"email": "carol@pooria.dev", "username": "carol", "password": "S3curePass!"},
    )
    uid = create.json()["id"]
    resp = authed_client.post(
        f"/api/v1/users/{uid}/roles",
        json={"role_name": "editor", "site_id": default_site["id"]},
    )
    assert resp.status_code == 201, resp.text

    # Revoke
    authed_client.delete(
        f"/api/v1/users/{uid}/roles/editor", params={"site_id": default_site["id"]}
    )
    # Idempotent: deleting again returns 204.
    resp = authed_client.delete(
        f"/api/v1/users/{uid}/roles/editor", params={"site_id": default_site["id"]}
    )
    assert resp.status_code == 204


def test_cannot_delete_builtin_role(authed_client):
    roles = authed_client.get("/api/v1/roles").json()
    editor = next(r for r in roles if r["name"] == "editor")
    resp = authed_client.delete(f"/api/v1/roles/{editor['id']}")
    assert resp.status_code == 400


def test_cannot_change_builtin_role_permissions(authed_client):
    roles = authed_client.get("/api/v1/roles").json()
    editor = next(r for r in roles if r["name"] == "editor")
    resp = authed_client.patch(
        f"/api/v1/roles/{editor['id']}", json={"permissions": ["users.manage"]}
    )
    assert resp.status_code == 400


def test_create_custom_role(authed_client):
    resp = authed_client.post(
        "/api/v1/roles",
        json={
            "name": "moderator",
            "label": "Moderator",
            "description": "Moderates comments.",
            "permissions": ["content.view", "content.edit_any"],
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["is_system"] is False
    assert "content.view" in body["permissions"]

    # Can be deleted.
    authed_client.delete(f"/api/v1/roles/{body['id']}")
