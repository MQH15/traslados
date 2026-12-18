"""Raíz de composición: aquí (y solo aquí) se conectan puertos con adaptadores."""
from __future__ import annotations

from dataclasses import dataclass

from src.application.ports.inbound.use_cases import AskAgentUseCase, DashboardUseCase
from src.application.ports.outbound.llm import LLMPort
from src.application.ports.outbound.repository import RawDocumentReader
from src.application.services.agent_service import AgentService
from src.application.services.dashboard_service import DashboardService
from src.application.services.query_service import ConversationQueryService
from src.application.services.agent_tools import ToolExecutor
from src.config import Settings
from src.adapters.outbound.persistence.cached_repository import CachedDocumentRepository
from src.adapters.outbound.persistence.local_reader import LocalFolderReader
from src.adapters.outbound.session.in_memory_session_store import InMemorySessionStore


@dataclass
class Container:
    """Los adaptadores de entrada solo ven puertos, nunca implementaciones."""

    agent: AskAgentUseCase
    dashboard: DashboardUseCase
    queries: ConversationQueryService


def build_reader(settings: Settings) -> RawDocumentReader:
    if settings.data_source == "sharepoint":
        from src.adapters.outbound.persistence.sharepoint_reader import SharePointReader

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
        from src.adapters.outbound.persistence.mongo_reader import MongoReader

        return MongoReader(settings.mongo_uri, settings.mongo_database)
    return LocalFolderReader(settings.local_data_path)


def build_llm(settings: Settings) -> LLMPort:
    from src.adapters.outbound.llm.aifoundry_llm import AIFoundryLLM

    missing = [n for n in ("AIFOUNDRY_ENDPOINT", "AIFOUNDRY_API_KEY", "AIFOUNDRY_MODEL") if not getattr(settings, n.lower())]
    if missing:
        raise RuntimeError("Faltan variables de Azure AI Foundry: " + ", ".join(missing))
    return AIFoundryLLM(settings.aifoundry_endpoint, settings.aifoundry_api_key, settings.aifoundry_model)


def build_container(settings: Settings, llm: LLMPort | None = None, reader: RawDocumentReader | None = None) -> Container:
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
