"""Puerto de salida: memoria de las conversaciones con el equipo."""
from __future__ import annotations

from typing import Any, Protocol


class SessionStore(Protocol):
    def get(self, session_id: str) -> list[dict[str, Any]]:
        ...

    def save(self, session_id: str, messages: list[dict[str, Any]]) -> None:
        ...

    def delete(self, session_id: str) -> None:
        ...
