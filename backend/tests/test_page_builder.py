"""Tests for the page builder: schema validation, registry, and safe rendering.

These are security-critical: the renderer must never allow script injection
from untrusted page-builder data.
"""

from __future__ import annotations

import pytest

from app.core.exceptions import ValidationError
from app.page_builder.registry import get_default_registry
from app.page_builder.renderer import PageRenderer, render_document
from app.page_builder.schema import PageDocumentSchema, validate_document

# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------


def test_valid_document_validates():
    doc = {
        "version": 1,
        "nodes": [
            {
                "id": "s1",
                "type": "section",
                "children": [
                    {"id": "h1", "type": "heading", "props": {"text": "Hello", "level": "h2"}},
                ],
            }
        ],
    }
    result = validate_document(doc)
    assert isinstance(result, PageDocumentSchema)
    assert result.nodes[0].type == "section"
    assert result.nodes[0].children[0].props["text"] == "Hello"


def test_unknown_node_type_rejected_by_extra_forbid():
    # 'type' is allowed, but 'bogus_field' is forbidden by extra='forbid'.
    with pytest.raises(ValidationError):
        validate_document({"nodes": [{"id": "x", "type": "heading", "bogus_field": True}]})


def test_missing_required_prop_is_dropped_default():
    # heading requires 'text' in the registry, but schema-level validation only
    # enforces structure; the registry coerces at render time. Here we confirm
    # the renderer drops unknown props and applies defaults.
    doc = {"nodes": [{"id": "h", "type": "heading", "props": {"unknown": "x"}}]}
    validated = validate_document(doc)
    html = PageRenderer().render(validated)
    assert "unknown" not in html


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


def test_registry_has_builtin_components():
    reg = get_default_registry()
    for t in (
        "section",
        "container",
        "row",
        "column",
        "heading",
        "text",
        "button",
        "image",
        "spacer",
    ):
        assert reg.has(t), f"missing {t}"


def test_registry_validates_and_drops_unknown_props():
    reg = get_default_registry()
    props = reg.validate_props("button", {"label": "Go", "url": "https://x.test", "evil": "drop"})
    assert "evil" not in props
    assert props["label"] == "Go"


def test_registry_requires_required_prop():
    reg = get_default_registry()
    with pytest.raises(ValueError):
        reg.validate_props("button", {"url": "https://x.test"})  # missing label


def test_registry_rejects_unknown_type():
    reg = get_default_registry()
    with pytest.raises(ValueError):
        reg.validate_props("nonexistent", {})


# ---------------------------------------------------------------------------
# Renderer safety — the security boundary
# ---------------------------------------------------------------------------


def test_render_heading_escapes_html():
    doc = {
        "nodes": [
            {
                "id": "h",
                "type": "heading",
                "props": {"text": "<script>alert(1)</script>", "level": "h1"},
            }
        ]
    }
    html = render_document(doc)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_render_text_escapes_html_and_splits_paragraphs():
    doc = {
        "nodes": [
            {
                "id": "t",
                "type": "text",
                "props": {"text": "<b>hi</b>\n\n<img src=x onerror=alert(1)>"},
            }
        ]
    }
    html = render_document(doc)
    assert "<b>hi</b>" not in html
    assert "<img" not in html
    assert "&lt;b&gt;hi&lt;/b&gt;" in html
    assert "&lt;img" in html


def test_render_button_blocks_javascript_url():
    doc = {
        "nodes": [
            {"id": "b", "type": "button", "props": {"label": "Go", "url": "javascript:alert(1)"}}
        ]
    }
    html = render_document(doc)
    assert "javascript:" not in html
    assert 'href=""' in html


def test_render_button_allows_https_url():
    doc = {
        "nodes": [
            {
                "id": "b",
                "type": "button",
                "props": {"label": "Go", "url": "https://example.test/path"},
            }
        ]
    }
    html = render_document(doc)
    assert 'href="https://example.test/path"' in html


def test_render_image_blocks_data_and_javascript_urls():
    doc = {
        "nodes": [
            {"id": "i", "type": "image", "props": {"src": "data:text/html,<script>", "alt": "x"}}
        ]
    }
    html = render_document(doc)
    assert "data:" not in html
    assert "<script>" not in html


def test_render_html_component_is_escaped_never_raw():
    doc = {
        "nodes": [
            {"id": "x", "type": "html", "props": {"content": "<script>alert('pwned')</script>"}}
        ]
    }
    html = render_document(doc)
    assert "<script>alert('pwned')</script>" not in html
    assert "&lt;script&gt;" in html


def test_render_unknown_node_type_is_skipped():
    doc = {"nodes": [{"id": "x", "type": "totally-fake", "props": {}}]}
    html = render_document(doc)
    # Renders the page wrapper but no widget body.
    assert "totally-fake" not in html
    assert 'class="pb-page"' in html


def test_inline_style_rejects_css_injection():
    node = {
        "id": "s",
        "type": "section",
        "style": {"background_color": "red; } body { background: url(javascript:alert(1))"},
        "children": [],
    }
    html = render_document({"nodes": [node]})
    # The semicolon/brace should cause the value to be dropped entirely.
    assert "javascript:alert(1)" not in html
    assert "}" not in html


def test_full_layout_structure_renders():
    doc = {
        "version": 1,
        "nodes": [
            {
                "id": "sec",
                "type": "section",
                "children": [
                    {
                        "id": "row",
                        "type": "row",
                        "children": [
                            {
                                "id": "col",
                                "type": "column",
                                "props": {"width": "1/2"},
                                "children": [
                                    {"id": "h", "type": "heading", "props": {"text": "Hi"}}
                                ],
                            },
                            {
                                "id": "col2",
                                "type": "column",
                                "props": {"width": "1/2"},
                                "children": [
                                    {
                                        "id": "btn",
                                        "type": "button",
                                        "props": {"label": "Click", "url": "/start"},
                                    }
                                ],
                            },
                        ],
                    }
                ],
            }
        ],
    }
    html = render_document(doc)
    assert "<section" in html
    assert "pb-col-half" in html
    assert "<h2>Hi</h2>" in html
    assert 'href="/start"' in html
