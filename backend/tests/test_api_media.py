"""API integration tests: media uploads, library, and file serving."""

from __future__ import annotations

import io


def _png_bytes() -> bytes:
    """Minimal valid 1x1 PNG."""
    return bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000d49444154789c63f8cf00000003000100184bbb6e0000000049454e44ae426082"
    )


def test_upload_and_list_media(authed_client, default_site):
    sid = default_site["id"]
    png = _png_bytes()
    resp = authed_client.post(
        f"/api/v1/media?site_id={sid}",
        files={"file": ("logo.png", io.BytesIO(png), "image/png")},
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["filename"].endswith(".png")
    assert item["url"].startswith("/media/")
    assert item["mime_type"] == "image/png"

    listing = authed_client.get(f"/api/v1/media?site_id={sid}").json()
    assert any(m["id"] == item["id"] for m in listing)


def test_upload_rejects_disallowed_extension(authed_client, default_site):
    sid = default_site["id"]
    resp = authed_client.post(
        f"/api/v1/media?site_id={sid}",
        files={"file": ("malware.exe", io.BytesIO(b"MZ\x90\x00"), "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_upload_rejects_oversize(authed_client, default_site, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "media_upload_max_bytes", 16)
    sid = default_site["id"]
    resp = authed_client.post(
        f"/api/v1/media?site_id={sid}",
        files={"file": ("big.png", io.BytesIO(b"x" * 1024), "image/png")},
    )
    assert resp.status_code == 400


def test_serve_media_file(authed_client, default_site):
    sid = default_site["id"]
    png = _png_bytes()
    up = authed_client.post(
        f"/api/v1/media?site_id={sid}",
        files={"file": ("logo.png", io.BytesIO(png), "image/png")},
    ).json()
    resp = authed_client.get(f"/media-files/{sid}/{up['filename']}")
    assert resp.status_code == 200
    assert resp.content == png


def test_serve_rejects_traversal(authed_client):
    resp = authed_client.get("/media-files/1/..%2F..%2Fetc%2Fpasswd")
    # Path component fails the regex -> 404.
    assert resp.status_code in (404, 422)


def test_delete_media(authed_client, default_site):
    sid = default_site["id"]
    up = authed_client.post(
        f"/api/v1/media?site_id={sid}",
        files={"file": ("logo.png", io.BytesIO(_png_bytes()), "image/png")},
    ).json()
    authed_client.delete(f"/api/v1/media/{up['id']}")
    assert authed_client.get(f"/media-files/{sid}/{up['filename']}").status_code == 404


def test_media_requires_permission(authed_client, default_site):
    # Create a subscriber and try to upload -> 403.
    authed_client.post(
        "/api/v1/users",
        json={
            "email": "sub2@pooria.dev",
            "username": "sub2",
            "password": "S3curePass!",
            "role": "subscriber",
        },
    )
    authed_client.post("/api/v1/auth/logout")
    authed_client.post(
        "/api/v1/auth/login", json={"email": "sub2@pooria.dev", "password": "S3curePass!"}
    )
    resp = authed_client.post(
        f"/api/v1/media?site_id={default_site['id']}",
        files={"file": ("x.png", io.BytesIO(_png_bytes()), "image/png")},
    )
    assert resp.status_code == 403
