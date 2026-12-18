"""Puertos de entrada: lo que la aplicación ofrece a los adaptadores primarios (API HTTP)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class AgentAnswer:
    session_id: str
    answer: str
    tools_used: list[dict[str, Any]] = field(default_factory=list)


class AskAgentUseCase(Protocol):
    def ask(self, session_id: str | None, question: str) -> AgentAnswer:
        ...

    def reset(self, session_id: str) -> None:
        ...


class DashboardUseCase(Protocol):
    def overview(self) -> dict[str, Any]:
        ...

    def refresh(self) -> dict[str, Any]:
        ...
