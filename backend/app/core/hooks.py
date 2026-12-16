"""Hook (filter) system.

Unlike the event dispatcher (notifications), hooks allow callables to *filter*
a value as it flows through the system. A hook is registered for a name with a
priority; when the hook is applied, every registered filter runs in priority
order, each receiving the current value plus keyword arguments, and returning
the next value.

This mirrors the classic CMS filter pattern (e.g. ``content.render``,
``page.title``, ``seo.meta``) that themes and plugins rely on.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.core.logging import get_logger

logger = get_logger("app.hooks")

Filter = Callable[..., Any]


@dataclass(order=True)
class _Registration:
    priority: int
    seq: int
    filter: Filter  # noqa: A003


class HookRegistry:
    """Priority-ordered filter registry."""

    def __init__(self) -> None:
        self._filters: dict[str, list[_Registration]] = {}

    def register(self, name: str, filter: Filter, priority: int = 10) -> None:
        bucket = self._filters.setdefault(name, [])
        bucket.append(_Registration(priority=priority, seq=len(bucket), filter=filter))
        bucket.sort()

    def unregister(self, name: str, filter: Filter) -> None:
        if name not in self._filters:
            return
        self._filters[name] = [r for r in self._filters[name] if r.filter is not filter]

    def apply(self, name: str, value: Any, **kwargs: Any) -> Any:
        """Run every filter registered for ``name`` over ``value``."""
        for reg in self._filters.get(name, []):
            try:
                value = reg.filter(value, **kwargs)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Hook %r filter failed: %s", name, exc)
        return value

    def has_filters(self, name: str) -> bool:
        return bool(self._filters.get(name))

    def clear(self) -> None:
        self._filters.clear()
