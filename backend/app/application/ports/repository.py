"""Puerto de salida: acceso a los datos del agente de cobranza."""
from __future__ import annotations

from typing import Protocol

from app.domain.models import DataSnapshot


class ConversationDataRepository(Protocol):
    def get_snapshot(self) -> DataSnapshot:
        """Devuelve los datos actuales (puede venir de caché)."""
        ...

    def refresh(self) -> DataSnapshot:
        """Fuerza la recarga desde la fuente."""
        ...


class RawDocumentReader(Protocol):
    """Lee documentos JSON crudos de una colección (carpeta, colección Mongo, etc.)."""

    def read_collection(self, collection: str) -> list[dict]:
        ...
