"""Puertos de salida (driven ports) para el acceso a datos."""
from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.models import DataSnapshot


class ConversationDataRepository(ABC):
    @abstractmethod
    def get_snapshot(self) -> DataSnapshot:
        """Devuelve los datos actuales (puede venir de caché)."""

    @abstractmethod
    def refresh(self) -> DataSnapshot:
        """Fuerza la recarga desde la fuente."""


class RawDocumentReader(ABC):
    """Lee documentos JSON crudos de una colección (carpeta de SharePoint, carpeta local, colección Mongo)."""

    @abstractmethod
    def read_collection(self, collection: str) -> list[dict]:
        ...
