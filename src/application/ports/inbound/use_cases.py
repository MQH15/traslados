"""Puertos de entrada (driving ports): lo que la aplicación ofrece a los adaptadores primarios."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentAnswer:
    session_id: str
    answer: str
    tools_used: list[dict[str, Any]] = field(default_factory=list)


class AskAgentUseCase(ABC):
    @abstractmethod
    def ask(self, session_id: str | None, question: str) -> AgentAnswer:
        """Responde una pregunta del equipo dentro de una sesión de conversación."""

    @abstractmethod
    def reset(self, session_id: str) -> None:
        """Olvida el historial de una sesión."""


class DashboardUseCase(ABC):
    @abstractmethod
    def overview(self) -> dict[str, Any]:
        """Indicadores generales para el panel."""

    @abstractmethod
    def refresh(self) -> dict[str, Any]:
        """Recarga los datos desde la fuente y devuelve los indicadores."""
