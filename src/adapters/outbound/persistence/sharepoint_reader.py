"""Lee las colecciones desde una biblioteca de documentos de SharePoint usando Microsoft Graph.

Estructura esperada dentro de la biblioteca (igual que la carpeta data/):
    <SHAREPOINT_ROOT_FOLDER>/chats/*.json
    <SHAREPOINT_ROOT_FOLDER>/appointments/*.json
    ...
Autenticación: registro de aplicación en Entra ID con permiso de aplicación
Sites.Read.All (o Sites.Selected sobre el sitio) y un client secret.
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx

from src.application.ports.outbound.repository import RawDocumentReader
from src.adapters.outbound.persistence.json_parsing import parse_json_documents

log = logging.getLogger(__name__)
GRAPH = "https://graph.microsoft.com/v1.0"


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
    ) -> None:
        self._tenant_id = tenant_id
        self._client_id = client_id
        self._client_secret = client_secret
        self._site_hostname = site_hostname
        self._site_path = site_path.strip("/")
        self._library_name = library_name
        self._root_folder = root_folder.strip("/")
        self._max_workers = max_workers
        self._http = httpx.Client(timeout=timeout)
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

    def _list_files(self, folder: str) -> list[dict]:
        drive_id = self._resolve_drive_id()
        path = quote(f"{self._root_folder}/{folder}".strip("/"))
        url = f"{GRAPH}/drives/{drive_id}/root:/{path}:/children?$top=999"
        files: list[dict] = []
        while url:
            try:
                page = self._get(url)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    log.warning("No existe la carpeta '%s' en SharePoint", path)
                    return []
                raise
            files.extend(i for i in page.get("value", []) if "file" in i and i["name"].lower().endswith((".json", ".jsonl")))
            url = page.get("@odata.nextLink")
        return files

    def _download(self, item: dict) -> list[dict]:
        url = item.get("@microsoft.graph.downloadUrl")
        try:
            resp = self._http.get(url)  # URL pre-firmada, no requiere token
            resp.raise_for_status()
            return parse_json_documents(resp.content.decode("utf-8-sig"))
        except Exception:
            log.exception("No se pudo leer %s", item.get("name"))
            return []

    def read_collection(self, collection: str) -> list[dict]:
        files = self._list_files(collection)
        docs: list[dict] = []
        with ThreadPoolExecutor(max_workers=self._max_workers) as pool:
            for result in pool.map(self._download, files):
                docs.extend(result)
        log.info("SharePoint: %d archivos, %d documentos en '%s'", len(files), len(docs), collection)
        return docs
