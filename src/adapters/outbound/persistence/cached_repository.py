"""Adaptador del puerto ConversationDataRepository que arma una fotografía
de los datos a partir de cualquier RawDocumentReader y la guarda en caché."""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from src.application.ports.outbound.repository import ConversationDataRepository, RawDocumentReader
from src.domain.models import DataSnapshot
from src.adapters.outbound.persistence.document_mapper import DocumentMapper

log = logging.getLogger(__name__)


class CachedDocumentRepository(ConversationDataRepository):
    def __init__(
        self,
        reader: RawDocumentReader,
        collections: dict[str, str],
        tz_name: str = "America/Lima",
        ttl_seconds: int = 600,
    ) -> None:
        self._reader = reader
        self._collections = collections  # nombre lógico -> nombre de carpeta/colección
        self._mapper = DocumentMapper(tz_name)
        self._tz = ZoneInfo(tz_name)
        self._ttl = ttl_seconds
        self._snapshot: DataSnapshot | None = None
        self._loaded_monotonic = 0.0
        self._lock = threading.Lock()

    def _map_all(self, name: str, fn):
        # Se conservan todos los documentos de todos los días (un cliente puede aparecer en varios días).
        items = []
        for raw in self._reader.read_collection(self._collections[name]):
            try:
                items.append(fn(raw))
            except Exception:  # un documento mal formado no debe tumbar la carga
                log.exception("No se pudo mapear un documento de %s (_id=%s)", name, raw.get("_id"))
        return items

    def refresh(self) -> DataSnapshot:
        with self._lock:
            started = time.monotonic()
            m = self._mapper
            snapshot = DataSnapshot(
                chats=self._map_all("chats", m.chat),
                appointments=self._map_all("appointments", m.appointment),
                payments=self._map_all("payments", m.payment),
                nps=self._map_all("nps", m.nps),
                customers=self._map_all("customers", m.customer),
                loaded_at=datetime.now(self._tz).replace(tzinfo=None),
            )
            self._snapshot = snapshot
            self._loaded_monotonic = time.monotonic()
            log.info(
                "Datos cargados en %.1fs: %d chats, %d citas, %d promesas, %d NPS, %d clientes",
                time.monotonic() - started, len(snapshot.chats), len(snapshot.appointments),
                len(snapshot.payments), len(snapshot.nps), len(snapshot.customers),
            )
            return snapshot

    def get_snapshot(self) -> DataSnapshot:
        expired = time.monotonic() - self._loaded_monotonic > self._ttl
        if self._snapshot is None or expired:
            return self.refresh()
        return self._snapshot
