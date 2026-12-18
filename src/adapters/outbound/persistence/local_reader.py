"""Lee las colecciones desde una carpeta local organizada por día de carga:

    data/<AAAA-MM-DD>/<coleccion>/*.json
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from src.application.ports.outbound.repository import LOAD_DATE_FIELD, RawDocumentReader
from src.adapters.outbound.persistence.json_parsing import parse_json_documents

log = logging.getLogger(__name__)
DAY_FOLDER = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class LocalFolderReader(RawDocumentReader):
    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)

    def _day_folders(self) -> list[Path]:
        if not self._root.is_dir():
            log.warning("No existe la carpeta %s", self._root)
            return []
        days = []
        for p in sorted(self._root.iterdir()):
            if p.is_dir() and DAY_FOLDER.match(p.name):
                days.append(p)
            elif p.is_dir():
                log.warning("Se ignora la carpeta %s: debe llamarse AAAA-MM-DD", p)
        return days

    def read_collection(self, collection: str) -> list[dict]:
        docs: list[dict] = []
        for day in self._day_folders():
            folder = day / collection
            if not folder.is_dir():
                continue
            for path in sorted(folder.glob("*.json*")):
                try:
                    for doc in parse_json_documents(path.read_text(encoding="utf-8")):
                        doc[LOAD_DATE_FIELD] = day.name
                        docs.append(doc)
                except ValueError:
                    log.exception("JSON inválido en %s", path)
        return docs
