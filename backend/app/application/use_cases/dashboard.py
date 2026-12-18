from __future__ import annotations

from typing import Any

from app.application.ports.repository import ConversationDataRepository
from app.application.use_cases.queries import ConversationQueryService


class DashboardService:
    def __init__(self, queries: ConversationQueryService, repository: ConversationDataRepository) -> None:
        self._queries = queries
        self._repo = repository

    def overview(self) -> dict[str, Any]:
        return self._queries.overview()

    def refresh(self) -> dict[str, Any]:
        self._repo.refresh()
        return self._queries.overview()
