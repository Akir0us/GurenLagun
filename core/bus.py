"""Lightweight in-process SignalBus for GurenLagun organs (zero network/WS overhead)."""
from __future__ import annotations

import threading
from typing import Any, Callable, Dict, List

Handler = Callable[[str, Dict[str, Any]], None]


class SignalBus:
    """Thread-safe pub/sub bus connecting pluggable organs inside one process."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subs: Dict[str, List[Handler]] = {}

    def subscribe(self, topic: str, handler: Handler) -> None:
        with self._lock:
            handlers = self._subs.setdefault(topic, [])
            if handler not in handlers:
                handlers.append(handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        with self._lock:
            handlers = self._subs.get(topic)
            if handlers and handler in handlers:
                handlers.remove(handler)

    def emit(self, topic: str, payload: Dict[str, Any] | None = None) -> int:
        data = dict(payload or {})
        with self._lock:
            handlers = list(self._subs.get(topic, ())) + list(self._subs.get('*', ()))
        for fn in handlers:
            try:
                fn(topic, data)
            except Exception:
                continue
        return len(handlers)
