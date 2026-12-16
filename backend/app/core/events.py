"""Lightweight synchronous event dispatcher.

Events are identified by a string name and carry an immutable payload. Module
code (and later plugins/themes) register listeners that are invoked in
registration order. Listeners must not raise; exceptions are logged and
swallowed so a faulty listener cannot break the dispatch path.

This is intentionally synchronous and in-process — suitable for a modular
monolith. It is the foundation that the hook system and plugin engine build on.
"""

from __future__ import annotations

import contextlib
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger

logger = get_logger("app.events")

Listener = Callable[[Any], Any]


@dataclass
class Event:
    """An immutable-ish event envelope."""

    name: str
    payload: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.payload.get(key, default)


class EventDispatcher:
    """In-process event dispatcher."""

    def __init__(self) -> None:
        self._listeners: dict[str, list[Listener]] = defaultdict(list)

    def subscribe(self, event_name: str, listener: Listener) -> None:
        """Register ``listener`` for ``event_name``."""
        if listener not in self._listeners[event_name]:
            self._listeners[event_name].append(listener)

    def unsubscribe(self, event_name: str, listener: Listener) -> None:
        with contextlib.suppress(ValueError):
            self._listeners[event_name].remove(listener)

    def dispatch(self, event_name: str, payload: dict[str, Any] | None = None) -> Event:
        """Dispatch ``event_name`` and return the (possibly mutated) Event.

        Listeners receive the :class:`Event` instance and may return a dict of
        payload overrides that are merged into the event payload.
        """
        event = Event(name=event_name, payload=dict(payload or {}))
        for listener in list(self._listeners.get(event_name, [])):
            try:
                result = listener(event)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Event listener for %r failed: %s", event_name, exc)
                continue
            if isinstance(result, dict):
                event.payload.update(result)
        return event

    def clear(self) -> None:
        self._listeners.clear()
