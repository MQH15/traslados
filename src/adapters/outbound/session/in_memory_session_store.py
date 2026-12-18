from __future__ import annotations

import threading
import time
from typing import Any

from src.application.ports.outbound.session_store import SessionStore


class InMemorySessionStore(SessionStore):
    """Historial de cada conversación del equipo, en memoria y con expiración."""

    def __init__(self, ttl_seconds: int = 4 * 3600) -> None:
        self._data: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._ttl = ttl_seconds
        self._lock = threading.Lock()

    def _purge(self) -> None:
        now = time.time()
        for key in [k for k, (ts, _) in self._data.items() if now - ts > self._ttl]:
            del self._data[key]

    def get(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock:
            self._purge()
            entry = self._data.get(session_id)
            return list(entry[1]) if entry else []

    def save(self, session_id: str, messages: list[dict[str, Any]]) -> None:
        with self._lock:
            self._data[session_id] = (time.time(), list(messages))

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._data.pop(session_id, None)
