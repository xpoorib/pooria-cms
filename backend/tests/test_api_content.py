"""API integration tests: content CRUD, revisions, taxonomy."""

from __future__ import annotations


def test_create_and_get_content(authed_client, default_site):
    resp = authed_client.post(
        "/api/v1/content",
        json={
            "site_id": default_site["id"],
            "type": "post",
            "title": "First Post",
            "body": "Hello world",
            "status": "draft",
            "tag_names": ["news", "intro"],
        },
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["slug"] == "first-post"
    assert set(item["tags"]) == {"news", "intro"}
    assert item["status"] == "draft"

    # GET by id
    got = authed_client.get(f"/api/v1/content/{item['id']}")
    assert got.status_code == 200
    assert got.json()["title"] == "First Post"


def test_slug_auto_generated_and_unique(authed_client, default_site):
    for _ in range(2):
        resp = authed_client.post(
            "/api/v1/content",
            json={"site_id": default_site["id"], "type": "post", "title": "Dup Title"},
            params={"site_id": default_site["id"]},
        )
        assert resp.status_code == 201
    listing = authed_client.get("/api/v1/content", params={"site_id": default_site["id"]}).json()
    slugs = [c["slug"] for c in listing]
    assert "dup-title" in slugs and "dup-title-1" in slugs


def test_list_content_filtering(authed_client, default_site):
    authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "Alpha", "status": "draft"},
        params={"site_id": default_site["id"]},
    )
    authed_client.post(
        "/api/v1/content",
        json={
            "site_id": default_site["id"],
            "type": "page",
            "title": "Beta Page",
            "status": "published",
        },
        params={"site_id": default_site["id"]},
    )
    posts = authed_client.get(
        "/api/v1/content", params={"site_id": default_site["id"], "type": "post"}
    ).json()
    assert all(c["type"] == "post" for c in posts)
    assert any(c["title"] == "Alpha" for c in posts)

    published = authed_client.get(
        "/api/v1/content", params={"site_id": default_site["id"], "status": "published"}
    ).json()
    assert all(c["status"] == "published" for c in published)


def test_update_creates_revision(authed_client, default_site):
    create = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "Rev"},
        params={"site_id": default_site["id"]},
    )
    cid = create.json()["id"]
    authed_client.patch(
        f"/api/v1/content/{cid}",
        json={"title": "Rev Updated", "body": "new body"},
        params={"site_id": default_site["id"]},
    )
    revs = authed_client.get(f"/api/v1/content/{cid}/revisions").json()
    assert len(revs) >= 2
    assert revs[0]["version"] >= 2


def test_restore_revision(authed_client, default_site):
    create = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "Orig"},
        params={"site_id": default_site["id"]},
    )
    cid = create.json()["id"]
    authed_client.patch(
        f"/api/v1/content/{cid}", json={"title": "Changed"}, params={"site_id": default_site["id"]}
    )
    revs = authed_client.get(f"/api/v1/content/{cid}/revisions").json()
    first_version_id = revs[-1]["id"]  # oldest revision
    resp = authed_client.post(f"/api/v1/content/{cid}/revisions/{first_version_id}/restore")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Orig"


def test_delete_moves_to_trash(authed_client, default_site):
    create = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "Trash Me"},
        params={"site_id": default_site["id"]},
    )
    cid = create.json()["id"]
    authed_client.delete(f"/api/v1/content/{cid}")
    item = authed_client.get(f"/api/v1/content/{cid}").json()
    assert item["status"] == "trash"
    # Permanent delete
    authed_client.delete(f"/api/v1/content/{cid}", params={"permanent": "true"})
    assert authed_client.get(f"/api/v1/content/{cid}").status_code == 404


def test_category_crud(authed_client, default_site):
    resp = authed_client.post(
        "/api/v1/taxonomy/categories",
        json={"site_id": default_site["id"], "name": "Tutorials", "description": "How-tos"},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 201, resp.text
    cat = resp.json()
    assert cat["slug"] == "tutorials"

    listing = authed_client.get(
        "/api/v1/taxonomy/categories", params={"site_id": default_site["id"]}
    ).json()
    assert any(c["name"] == "Tutorials" for c in listing)

    updated = authed_client.patch(
        f"/api/v1/taxonomy/categories/{cat['id']}", json={"name": "Guides"}
    ).json()
    assert updated["name"] == "Guides"

    authed_client.delete(f"/api/v1/taxonomy/categories/{cat['id']}")
    listing = authed_client.get(
        "/api/v1/taxonomy/categories", params={"site_id": default_site["id"]}
    ).json()
    assert all(c["name"] != "Guides" for c in listing)


def test_tags_crud(authed_client, default_site):
    resp = authed_client.post(
        "/api/v1/taxonomy/tags",
        json={"site_id": default_site["id"], "name": "Python"},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 201, resp.text
    listing = authed_client.get(
        "/api/v1/taxonomy/tags", params={"site_id": default_site["id"]}
    ).json()
    assert any(t["name"] == "Python" for t in listing)


def test_invalid_status_rejected(authed_client, default_site):
    resp = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "X", "status": "bogus"},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 400
