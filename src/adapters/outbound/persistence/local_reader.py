"""Lee las colecciones desde una carpeta local (una subcarpeta por colección).
Útil para desarrollo y pruebas con la carpeta data/."""
from __future__ import annotations

import logging
from pathlib import Path

from src.application.ports.outbound.repository import RawDocumentReader
from src.adapters.outbound.persistence.json_parsing import parse_json_documents

log = logging.getLogger(__name__)


class LocalFolderReader(RawDocumentReader):
    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)

    def read_collection(self, collection: str) -> list[dict]:
        folder = self._root / collection
        if not folder.is_dir():
            log.warning("No existe la carpeta %s", folder)
            return []
        docs: list[dict] = []
        for path in sorted(folder.glob("*.json*")):
            try:
                docs.extend(parse_json_documents(path.read_text(encoding="utf-8")))
            except ValueError:
                log.exception("JSON inválido en %s", path)
        return docs
