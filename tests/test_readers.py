from __future__ import annotations

import json

import httpx

from src.adapters.outbound.persistence.cached_repository import CachedDocumentRepository
from src.adapters.outbound.persistence.local_reader import LocalFolderReader
from src.adapters.outbound.persistence.sharepoint_reader import SharePointReader
from src.application.services.query_service import ConversationQueryService

COLLECTIONS = {"chats": "chats", "appointments": "appointments", "payments": "payments",
               "nps": "nps", "customers": "du_customer_proc"}


def _write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def test_local_reader_reads_every_day_and_tags_load_date(tmp_path):
    _write(tmp_path / "2026-12-17" / "nps" / "b.json", {"_id": "b", "score": 9})
    _write(tmp_path / "2026-12-18" / "nps" / "c.json", {"_id": "c", "score": 10})
    _write(tmp_path / "nps" / "a.json", {"_id": "a", "score": 5})  # sin carpeta de día: se ignora
    docs = LocalFolderReader(tmp_path).read_collection("nps")
    assert [(d["_id"], d["_load_date"]) for d in docs] == [("b", "2026-12-17"), ("c", "2026-12-18")]


def test_customer_in_several_days_keeps_full_history(tmp_path):
    _write(tmp_path / "2026-12-17" / "du_customer_proc" / "1.json",
           {"_id": "1", "cic": "1", "user_name": "Ana", "qty_overdue_days": "3", "classification": "Intencionado"})
    _write(tmp_path / "2026-12-18" / "du_customer_proc" / "1.json",
           {"_id": "1", "cic": "1", "user_name": "Ana", "qty_overdue_days": "4", "classification": "Alto riesgo"})
    repo = CachedDocumentRepository(LocalFolderReader(tmp_path), COLLECTIONS)
    snapshot = repo.get_snapshot()
    assert len(snapshot.customers) == 2
    assert [c.overdue_days for c in snapshot.customer_history("1")] == [3, 4]

    queries = ConversationQueryService(repo)
    profile = queries.get_customer("1")
    assert profile["cliente"]["dias_en_gestion"] == 2
    assert [h["clasificacion"] for h in profile["historial_por_dia"]] == ["Intencionado", "Alto riesgo"]
    # el filtro encuentra al cliente aunque solo cumpla en un día anterior
    found = queries.search_customers(classification="intencionado")
    assert found["total_clientes"] == 1
    assert found["clientes"][0]["dias_que_cumple_el_filtro"] == ["2026-12-17"]
    assert found["clientes"][0]["clasificacion"] == "Intencionado"
    assert queries.overview()["clientes_unicos_en_gestion"] == 1
    assert queries.overview()["registros_de_gestion"] == 2


def test_sharepoint_reader_walks_daily_folders():
    files = {
        "data": [{"name": "2026-12-17", "folder": {}}, {"name": "2026-12-18", "folder": {}}, {"name": "otros", "folder": {}}],
        "data/2026-12-17/nps": [{"name": "x.json", "file": {}, "@microsoft.graph.downloadUrl": "https://dl/x"}],
        "data/2026-12-18/nps": [{"name": "y.json", "file": {}, "@microsoft.graph.downloadUrl": "https://dl/y"},
                                {"name": "notas.txt", "file": {}}],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "login.microsoftonline.com" in url:
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        if url.startswith("https://dl/"):
            return httpx.Response(200, json={"_id": url[-1], "score": 8})
        if "/drives?" in url or url.endswith("/drives"):
            return httpx.Response(200, json={"value": [{"id": "d1", "name": "Documentos compartidos"}]})
        if "/sites/" in url and "/drives" not in url:
            return httpx.Response(200, json={"id": "site1"})
        for path, items in files.items():
            if f"root:/{path}:/children" in httpx.URL(url).path or f"root:/{path}:/children" in request.url.raw_path.decode():
                return httpx.Response(200, json={"value": items})
        return httpx.Response(404, json={})

    reader = SharePointReader("t", "c", "s", "empresa.sharepoint.com", "sites/Cobranzas",
                              root_folder="data", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    docs = reader.read_collection("nps")
    assert sorted((d["_id"], d["_load_date"]) for d in docs) == [("x", "2026-12-17"), ("y", "2026-12-18")]
