"""Adaptador opcional para leer directo de MongoDB (requiere `pip install pymongo`).
Se deja listo por si en el futuro se conecta sin pasar por SharePoint."""
from __future__ import annotations

from src.application.ports.outbound.repository import RawDocumentReader


class MongoReader(RawDocumentReader):
    def __init__(self, uri: str, database: str) -> None:
        from pymongo import MongoClient  # import diferido: dependencia opcional

        self._db = MongoClient(uri)[database]

    def read_collection(self, collection: str) -> list[dict]:
        docs = []
        for doc in self._db[collection].find():
            doc["_id"] = str(doc["_id"])
            docs.append(doc)
        return docs
