"""Raíz de composición: aquí (y solo aquí) se conectan puertos con adaptadores."""
from __future__ import annotations

from dataclasses import dataclass

from app.application.ports.repository import RawDocumentReader
from app.application.use_cases.agent import AgentService
from app.application.use_cases.dashboard import DashboardService
from app.application.use_cases.queries import ConversationQueryService
from app.application.use_cases.tools import ToolExecutor
from app.config import Settings
from app.infrastructure.data_sources.cached_repository import CachedDocumentRepository
from app.infrastructure.data_sources.local_reader import LocalFolderReader
from app.infrastructure.memory.in_memory_sessions import InMemorySessionStore


@dataclass
class Container:
    agent: AgentService
    dashboard: DashboardService
    queries: ConversationQueryService


def build_reader(settings: Settings) -> RawDocumentReader:
    if settings.data_source == "sharepoint":
        from app.infrastructure.data_sources.sharepoint_reader import SharePointReader

        missing = [n for n in ("sharepoint_tenant_id", "sharepoint_client_id", "sharepoint_client_secret",
                               "sharepoint_hostname", "sharepoint_site_path") if not getattr(settings, n)]
        if missing:
            raise RuntimeError("Faltan variables de SharePoint: " + ", ".join(m.upper() for m in missing))
        return SharePointReader(
            tenant_id=settings.sharepoint_tenant_id,
            client_id=settings.sharepoint_client_id,
            client_secret=settings.sharepoint_client_secret,
            site_hostname=settings.sharepoint_hostname,
            site_path=settings.sharepoint_site_path,
            library_name=settings.sharepoint_library,
            root_folder=settings.sharepoint_root_folder,
        )
    if settings.data_source == "mongo":
        from app.infrastructure.data_sources.mongo_reader import MongoReader

        return MongoReader(settings.mongo_uri, settings.mongo_database)
    return LocalFolderReader(settings.local_data_path)


def build_llm(settings: Settings):
    from app.infrastructure.llm.aifoundry import AIFoundryLLM

    missing = [n for n in ("AIFOUNDRY_ENDPOINT", "AIFOUNDRY_API_KEY", "AIFOUNDRY_MODEL") if not getattr(settings, n.lower())]
    if missing:
        raise RuntimeError("Faltan variables de Azure AI Foundry: " + ", ".join(missing))
    return AIFoundryLLM(settings.aifoundry_endpoint, settings.aifoundry_api_key, settings.aifoundry_model)


def build_container(settings: Settings, llm=None, reader: RawDocumentReader | None = None) -> Container:
    repository = CachedDocumentRepository(
        reader or build_reader(settings),
        settings.collections,
        tz_name=settings.timezone,
        ttl_seconds=settings.cache_ttl_seconds,
    )
    queries = ConversationQueryService(repository, mask_pii=settings.mask_pii)
    agent = AgentService(
        llm=llm or build_llm(settings),
        tools=ToolExecutor(queries),
        sessions=InMemorySessionStore(),
        timezone=settings.timezone,
    )
    return Container(agent=agent, dashboard=DashboardService(queries, repository), queries=queries)
