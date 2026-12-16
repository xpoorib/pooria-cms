"""Tests for core utilities, config, events, and hooks."""

from __future__ import annotations

from app.core.config import get_settings, reset_settings
from app.core.events import EventDispatcher
from app.core.hooks import HookRegistry
from app.core.utils import Page, slugify, truncate, unique_slug

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


def test_settings_defaults_to_sqlite():
    reset_settings()
    s = get_settings()
    assert s.environment == "testing"
    assert s.resolved_database_url.startswith("sqlite")
    assert s.is_sqlite is True
    assert s.is_postgres is False


def test_allowed_upload_extensions_parsed():
    reset_settings()
    s = get_settings()
    assert "jpg" in s.allowed_upload_ext_set
    assert "PDF" not in s.allowed_upload_ext_set  # lowercased
    assert "" not in s.allowed_upload_ext_set


# ---------------------------------------------------------------------------
# Slugify
# ---------------------------------------------------------------------------


def test_slugify_basic():
    assert slugify("Hello World!") == "hello-world"
    assert slugify("  Multiple   Spaces  ") == "multiple-spaces"
    assert slugify("UPPER-case__mix") == "upper-case-mix"


def test_slugify_unicode_and_persian():
    # Persian is a first-class language: letters are preserved in the slug.
    slug = slugify("سلام دنیا")
    assert slug, "Persian title must produce a non-empty slug"
    # No spaces or punctuation, only word characters and the separator.
    assert " " not in slug
    assert "!" not in slug
    # Persian letters preserved.
    assert any("\u0600" <= ch <= "\u06ff" for ch in slug)


def test_slugify_empty():
    assert slugify("") == ""
    assert slugify("!!!") == ""


def test_unique_slug_no_collision():
    assert unique_slug("My Post", set()) == "my-post"
    assert unique_slug("My Post", {"my-post"}) == "my-post-1"
    assert unique_slug("My Post", {"my-post", "my-post-1"}) == "my-post-2"


def test_unique_slug_falls_back_for_empty():
    assert unique_slug("", set()) == "item"


def test_truncate():
    assert truncate("short", 10) == "short"
    assert truncate("a" * 100, 10) == "aaaaaaaaa…"  # 9 chars + ellipsis
    assert truncate("", 10) == ""


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


def test_event_dispatcher_calls_listeners():
    disp = EventDispatcher()
    calls = []
    disp.subscribe("content.created", lambda e: calls.append(e.get("id")))
    disp.dispatch("content.created", {"id": 42})
    assert calls == [42]


def test_event_listener_can_mutate_payload():
    disp = EventDispatcher()
    disp.subscribe("page.title", lambda e: {"title": e.get("title").upper()})
    event = disp.dispatch("page.title", {"title": "hello"})
    assert event.payload["title"] == "HELLO"


def test_event_dispatcher_swallows_listener_errors():
    disp = EventDispatcher()
    disp.subscribe("boom", lambda e: (_ for _ in ()).throw(ValueError("x")))
    # Must not raise.
    event = disp.dispatch("boom", {})
    assert event.name == "boom"


# ---------------------------------------------------------------------------
# Hooks
# ---------------------------------------------------------------------------


def test_hook_priority_order():
    hooks = HookRegistry()
    hooks.register("seo.title", lambda v, **k: v + " [low]", priority=20)
    hooks.register("seo.title", lambda v, **k: v + " [high]", priority=5)
    out = hooks.apply("seo.title", "Home")
    assert out == "Home [high] [low]"


def test_hook_no_filters_returns_value_unchanged():
    hooks = HookRegistry()
    assert hooks.apply("nothing.registered", "value") == "value"


def test_hook_error_does_not_break_chain():
    hooks = HookRegistry()
    hooks.register("chain", lambda v, **k: (_ for _ in ()).throw(RuntimeError("x")), priority=1)
    hooks.register("chain", lambda v, **k: v + " ok", priority=2)
    assert hooks.apply("chain", "v") == "v ok"


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------


def test_page_metadata():
    p = Page(offset=20, limit=10, total=55)
    assert p.page == 3
    assert p.pages == 6
    d = p.to_dict()
    assert d["total"] == 55 and d["pages"] == 6
