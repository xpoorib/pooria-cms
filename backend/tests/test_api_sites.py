"""API integration tests: sites and domains."""

from __future__ import annotations


def test_default_site_exists_after_setup(default_site):
    assert default_site["is_default"] is True
    assert default_site["slug"] == "primary"


def test_create_site(authed_client):
    resp = authed_client.post(
        "/api/v1/sites",
        json={"name": "Marketing", "slug": "marketing", "is_default": False},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["slug"] == "marketing"


def test_duplicate_slug_conflict(authed_client):
    authed_client.post("/api/v1/sites", json={"name": "A", "slug": "dup"})
    resp = authed_client.post("/api/v1/sites", json={"name": "B", "slug": "dup"})
    assert resp.status_code == 409


def test_update_site(authed_client, default_site):
    resp = authed_client.patch(
        f"/api/v1/sites/{default_site['id']}",
        json={"description": "Updated description"},
    )
    assert resp.status_code == 200
    assert resp.json()["description"] == "Updated description"


def test_cannot_delete_default_site(authed_client, default_site):
    resp = authed_client.delete(f"/api/v1/sites/{default_site['id']}")
    assert resp.status_code == 409


def test_delete_non_default_site(authed_client):
    create = authed_client.post("/api/v1/sites", json={"name": "Temp", "slug": "temp"})
    sid = create.json()["id"]
    resp = authed_client.delete(f"/api/v1/sites/{sid}")
    assert resp.status_code == 204
    assert authed_client.get(f"/api/v1/sites/{sid}").status_code == 404


def test_domain_management(authed_client, default_site):
    sid = default_site["id"]
    resp = authed_client.post(
        f"/api/v1/sites/{sid}/domains", json={"hostname": "example.test", "is_primary": True}
    )
    assert resp.status_code == 201, resp.text
    domain = resp.json()
    assert domain["hostname"] == "example.test"
    assert domain["is_primary"] is True

    listing = authed_client.get(f"/api/v1/sites/{sid}/domains").json()
    assert len(listing) == 1

    authed_client.delete(f"/api/v1/sites/{sid}/domains/{domain['id']}")
    listing = authed_client.get(f"/api/v1/sites/{sid}/domains").json()
    assert len(listing) == 0


def test_duplicate_domain_conflict(authed_client, default_site):
    sid = default_site["id"]
    authed_client.post(f"/api/v1/sites/{sid}/domains", json={"hostname": "dup.test"})
    resp = authed_client.post(f"/api/v1/sites/{sid}/domains", json={"hostname": "dup.test"})
    assert resp.status_code == 409
