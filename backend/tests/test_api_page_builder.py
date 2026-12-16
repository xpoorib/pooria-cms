"""API integration tests: page builder documents (save/load/render)."""

from __future__ import annotations

SAMPLE_DOC = {
    "version": 1,
    "nodes": [
        {
            "id": "sec1",
            "type": "section",
            "children": [
                {"id": "h1", "type": "heading", "props": {"text": "Welcome", "level": "h1"}},
                {"id": "t1", "type": "text", "props": {"text": "Hello\n\nworld"}},
            ],
        }
    ],
}


def test_list_components(authed_client):
    resp = authed_client.get("/api/v1/page-builder/components")
    assert resp.status_code == 200
    types = {c["type"] for c in resp.json()}
    assert {"section", "heading", "text", "button"} <= types


def test_save_and_load_document(authed_client, default_site):
    # Create a page first.
    page = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "page", "title": "Home"},
        params={"site_id": default_site["id"]},
    ).json()
    pid = page["id"]

    resp = authed_client.put(
        f"/api/v1/page-builder/documents/{pid}",
        json={"document": SAMPLE_DOC, "css": None},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["version"] == 1

    loaded = authed_client.get(f"/api/v1/page-builder/documents/{pid}").json()
    assert loaded["document"]["nodes"][0]["type"] == "section"
    assert loaded["document"]["nodes"][0]["children"][0]["props"]["text"] == "Welcome"


def test_save_increments_version(authed_client, default_site):
    page = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "page", "title": "V"},
        params={"site_id": default_site["id"]},
    ).json()
    pid = page["id"]
    authed_client.put(
        f"/api/v1/page-builder/documents/{pid}",
        json={"document": SAMPLE_DOC},
        params={"site_id": default_site["id"]},
    )
    r2 = authed_client.put(
        f"/api/v1/page-builder/documents/{pid}",
        json={
            "document": {
                "version": 1,
                "nodes": [{"id": "h", "type": "heading", "props": {"text": "New"}}],
            }
        },
        params={"site_id": default_site["id"]},
    )
    assert r2.json()["version"] == 2


def test_document_only_for_pages(authed_client, default_site):
    post = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "post", "title": "P"},
        params={"site_id": default_site["id"]},
    ).json()
    resp = authed_client.put(
        f"/api/v1/page-builder/documents/{post['id']}",
        json={"document": SAMPLE_DOC},
        params={"site_id": default_site["id"]},
    )
    assert resp.status_code == 400


def test_render_endpoint_escapes_html(authed_client):
    doc = {"nodes": [{"id": "h", "type": "heading", "props": {"text": "<script>x</script>"}}]}
    resp = authed_client.post("/api/v1/page-builder/render", json={"document": doc})
    assert resp.status_code == 200
    html = resp.json()["html"]
    assert "<script>x</script>" not in html
    assert "&lt;script&gt;" in html


def test_empty_document_returns_blank_structure(authed_client, default_site):
    page = authed_client.post(
        "/api/v1/content",
        json={"site_id": default_site["id"], "type": "page", "title": "Empty"},
        params={"site_id": default_site["id"]},
    ).json()
    loaded = authed_client.get(f"/api/v1/page-builder/documents/{page['id']}").json()
    assert loaded["document"]["nodes"] == []
