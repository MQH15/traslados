"""Puerto de salida: memoria de las conversaciones con el equipo."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class SessionStore(ABC):
    @abstractmethod
    def get(self, session_id: str) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def save(self, session_id: str, messages: list[dict[str, Any]]) -> None:
        ...

    @abstractmethod
    def delete(self, session_id: str) -> None:
        ...
