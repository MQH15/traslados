from __future__ import annotations

from typing import Any

from src.application.ports.inbound.use_cases import DashboardUseCase
from src.application.ports.outbound.repository import ConversationDataRepository
from src.application.services.query_service import ConversationQueryService


class DashboardService(DashboardUseCase):
    def __init__(self, queries: ConversationQueryService, repository: ConversationDataRepository) -> None:
        self._queries = queries
        self._repo = repository

    def overview(self) -> dict[str, Any]:
        return self._queries.overview()

    def refresh(self) -> dict[str, Any]:
        self._repo.refresh()
        return self._queries.overview()
