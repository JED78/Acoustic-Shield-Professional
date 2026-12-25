"""Lightweight in-process event bus for loose coupling between modules.

Used so the GUI never reaches directly into the audio engine internals;
instead both sides subscribe to typed events. All handlers are called
synchronously in the emitter thread unless otherwise documented.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Event:
    type: str
    payload: dict[str, Any] = field(default_factory=dict)


class EventBus:
    """Simple publish/subscribe bus.

    Subscribers register a callable by event type; emitting dispatches to all
    registered handlers for that type plus any wildcard handlers.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[Callable[[Event], None]]] = {}
        self._wildcards: list[Callable[[Event], None]] = []

    def subscribe(self, event_type: str, handler: Callable[[Event], None]) -> None:
        self._handlers.setdefault(event_type, []).append(handler)

    def subscribe_all(self, handler: Callable[[Event], None]) -> None:
        self._wildcards.append(handler)

    def unsubscribe(self, event_type: str, handler: Callable[[Event], None]) -> None:
        handlers = self._handlers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    def emit(self, type: str, **payload: Any) -> None:
        event = Event(type=type, payload=payload)
        for handler in self._handlers.get(type, []):
            try:
                handler(event)
            except Exception:
                # Never let a subscriber crash the publisher.
                pass
        for handler in list(self._wildcards):
            try:
                handler(event)
            except Exception:
                pass

    def handlers_count(self, event_type: str) -> int:
        return len(self._handlers.get(event_type, []))
