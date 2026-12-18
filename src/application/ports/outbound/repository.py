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


LOAD_DATE_FIELD = "_load_date"


class RawDocumentReader(ABC):
    """Lee documentos JSON crudos de una colección (carpeta de SharePoint, carpeta local, colección Mongo)."""

    @abstractmethod
    def read_collection(self, collection: str) -> list[dict]:
        """Devuelve todos los documentos de todos los días de carga.

        Cada documento trae en LOAD_DATE_FIELD el día de carga ("AAAA-MM-DD") del que proviene.
        Un mismo documento puede aparecer varias veces (una por día) y se conservan todas.
        """
