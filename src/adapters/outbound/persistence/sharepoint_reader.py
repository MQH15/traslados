"""Lee las colecciones desde una biblioteca de documentos de SharePoint usando Microsoft Graph.

Estructura esperada dentro de la biblioteca (igual que la carpeta data/):
    <SHAREPOINT_ROOT_FOLDER>/<AAAA-MM-DD>/<coleccion>/*.json
Autenticación: registro de aplicación en Entra ID con permiso de aplicación
Sites.Read.All (o Sites.Selected sobre el sitio) y un client secret.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx

from src.application.ports.outbound.repository import LOAD_DATE_FIELD, RawDocumentReader
from src.adapters.outbound.persistence.json_parsing import parse_json_documents

log = logging.getLogger(__name__)
GRAPH = "https://graph.microsoft.com/v1.0"
DAY_FOLDER = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class SharePointReader(RawDocumentReader):
    def __init__(
        self,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        site_hostname: str,
        site_path: str,
        library_name: str = "Documentos compartidos",
        root_folder: str = "",
        max_workers: int = 8,
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._tenant_id = tenant_id
        self._client_id = client_id
        self._client_secret = client_secret
        self._site_hostname = site_hostname
        self._site_path = site_path.strip("/")
        self._library_name = library_name
        self._root_folder = root_folder.strip("/")
        self._max_workers = max_workers
        self._http = http_client or httpx.Client(timeout=timeout)
        self._token: str | None = None
        self._token_expires = 0.0
        self._drive_id: str | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ auth
    def _get_token(self) -> str:
        with self._lock:
            if self._token and time.time() < self._token_expires - 60:
                return self._token
            resp = self._http.post(
                f"https://login.microsoftonline.com/{self._tenant_id}/oauth2/v2.0/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "scope": "https://graph.microsoft.com/.default",
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            self._token = payload["access_token"]
            self._token_expires = time.time() + int(payload.get("expires_in", 3600))
            return self._token

    def _get(self, url: str) -> dict:
        resp = self._http.get(url, headers={"Authorization": f"Bearer {self._get_token()}"})
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------ drive
    def _resolve_drive_id(self) -> str:
        if self._drive_id:
            return self._drive_id
        site = self._get(f"{GRAPH}/sites/{self._site_hostname}:/{self._site_path}")
        drives = self._get(f"{GRAPH}/sites/{site['id']}/drives")["value"]
        wanted = self._library_name.lower()
        for drive in drives:
            web_url = drive.get("webUrl", "").rstrip("/").lower()
            if drive.get("name", "").lower() == wanted or web_url.endswith("/" + quote(wanted)):
                self._drive_id = drive["id"]
                return self._drive_id
        names = ", ".join(d.get("name", "") for d in drives)
        raise RuntimeError(f"No se encontró la biblioteca '{self._library_name}'. Disponibles: {names}")

    def _children(self, path: str) -> list[dict] | None:
        """Lista el contenido de una carpeta (None si no existe)."""
        drive_id = self._resolve_drive_id()
        target = f"root:/{quote(path)}:" if path else "root"
        url = f"{GRAPH}/drives/{drive_id}/{target}/children?$top=999"
        items: list[dict] = []
        while url:
            try:
                page = self._get(url)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    return None
                raise
            items.extend(page.get("value", []))
            url = page.get("@odata.nextLink")
        return items

    def _list_files(self, collection: str) -> list[tuple[str, dict]]:
        """Devuelve (día, archivo) para cada JSON de la colección en todas las carpetas de día."""
        root_items = self._children(self._root_folder)
        if root_items is None:
            log.warning("No existe la carpeta '%s' en SharePoint", self._root_folder)
            return []
        days = sorted(i["name"] for i in root_items if "folder" in i and DAY_FOLDER.match(i["name"]))
        files: list[tuple[str, dict]] = []
        for day in days:
            path = f"{self._root_folder}/{day}/{collection}".strip("/")
            for item in self._children(path) or []:
                if "file" in item and item["name"].lower().endswith((".json", ".jsonl")):
                    files.append((day, item))
        return files

    def _download(self, entry: tuple[str, dict]) -> list[dict]:
        day, item = entry
        url = item.get("@microsoft.graph.downloadUrl")
        try:
            resp = self._http.get(url)  # URL pre-firmada, no requiere token
            resp.raise_for_status()
            docs = parse_json_documents(resp.content.decode("utf-8-sig"))
        except Exception:
            log.exception("No se pudo leer %s/%s", day, item.get("name"))
            return []
        for doc in docs:
            doc[LOAD_DATE_FIELD] = day
        return docs

    def read_collection(self, collection: str) -> list[dict]:
        files = self._list_files(collection)
        docs: list[dict] = []
        with ThreadPoolExecutor(max_workers=self._max_workers) as pool:
            for result in pool.map(self._download, files):
                docs.extend(result)
        log.info("SharePoint: %d archivos, %d documentos en '%s'", len(files), len(docs), collection)
        return docs
