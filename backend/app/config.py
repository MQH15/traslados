"""Configuración leída desde variables de entorno (o un archivo .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _bool(name: str, default: bool) -> bool:
    return _env(name, str(default)).lower() in ("1", "true", "yes", "si", "sí")


@dataclass
class Settings:
    aifoundry_endpoint: str = field(default_factory=lambda: _env("AIFOUNDRY_ENDPOINT"))
    aifoundry_api_key: str = field(default_factory=lambda: _env("AIFOUNDRY_API_KEY"))
    aifoundry_model: str = field(default_factory=lambda: _env("AIFOUNDRY_MODEL"))

    # local | sharepoint | mongo
    data_source: str = field(default_factory=lambda: _env("DATA_SOURCE", "local").lower())
    local_data_path: str = field(default_factory=lambda: _env("LOCAL_DATA_PATH", str(Path(__file__).resolve().parents[2] / "data")))

    sharepoint_tenant_id: str = field(default_factory=lambda: _env("SHAREPOINT_TENANT_ID"))
    sharepoint_client_id: str = field(default_factory=lambda: _env("SHAREPOINT_CLIENT_ID"))
    sharepoint_client_secret: str = field(default_factory=lambda: _env("SHAREPOINT_CLIENT_SECRET"))
    sharepoint_hostname: str = field(default_factory=lambda: _env("SHAREPOINT_HOSTNAME"))  # contoso.sharepoint.com
    sharepoint_site_path: str = field(default_factory=lambda: _env("SHAREPOINT_SITE_PATH"))  # sites/Cobranzas
    sharepoint_library: str = field(default_factory=lambda: _env("SHAREPOINT_LIBRARY", "Documentos compartidos"))
    sharepoint_root_folder: str = field(default_factory=lambda: _env("SHAREPOINT_ROOT_FOLDER", "data"))

    mongo_uri: str = field(default_factory=lambda: _env("MONGO_URI"))
    mongo_database: str = field(default_factory=lambda: _env("MONGO_DATABASE"))

    collection_chats: str = field(default_factory=lambda: _env("COLLECTION_CHATS", "chats"))
    collection_appointments: str = field(default_factory=lambda: _env("COLLECTION_APPOINTMENTS", "appointments"))
    collection_payments: str = field(default_factory=lambda: _env("COLLECTION_PAYMENTS", "payments"))
    collection_nps: str = field(default_factory=lambda: _env("COLLECTION_NPS", "nps"))
    collection_customers: str = field(default_factory=lambda: _env("COLLECTION_CUSTOMERS", "du_customer_proc"))

    timezone: str = field(default_factory=lambda: _env("TIMEZONE", "America/Lima"))
    cache_ttl_seconds: int = field(default_factory=lambda: int(_env("CACHE_TTL_SECONDS", "600")))
    mask_pii: bool = field(default_factory=lambda: _bool("MASK_PII", True))
    cors_origins: list[str] = field(default_factory=lambda: [o for o in _env("CORS_ORIGINS", "http://localhost:5173").split(",") if o])

    @property
    def collections(self) -> dict[str, str]:
        return {
            "chats": self.collection_chats,
            "appointments": self.collection_appointments,
            "payments": self.collection_payments,
            "nps": self.collection_nps,
            "customers": self.collection_customers,
        }
