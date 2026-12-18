from __future__ import annotations

import json

from fastapi.testclient import TestClient

from src.application.ports.outbound.llm import LLMResponse, ToolCall
from src.adapters.outbound.llm.aifoundry_llm import normalize_endpoint
from src.main import create_app
from tests.conftest import ScriptedLLM


def test_agent_runs_tool_and_answers(make_container):
    llm = ScriptedLLM([
        LLMResponse(content=None, tool_calls=[ToolCall(id="1", name="estadisticas_nps", arguments={})]),
        LLMResponse(content="El NPS promedio es 8."),
    ])
    container = make_container(llm)
    answer = container.agent.ask(None, "¿Cómo va el NPS?")
    assert answer.answer == "El NPS promedio es 8."
    assert answer.tools_used == [{"herramienta": "estadisticas_nps", "parametros": {}}]
    tool_msg = llm.calls[1][-1]
    assert tool_msg["role"] == "tool" and json.loads(tool_msg["content"])["respuestas"] == 2

    # la sesión conserva el historial
    llm.responses.append(LLMResponse(content="ok"))
    container.agent.ask(answer.session_id, "gracias")
    assert [m["role"] for m in llm.calls[-1][1:]] == ["user", "assistant", "user"]


def test_unknown_tool_is_reported_to_model(make_container):
    llm = ScriptedLLM([
        LLMResponse(content=None, tool_calls=[ToolCall(id="1", name="no_existe", arguments={})]),
        LLMResponse(content="listo"),
    ])
    make_container(llm).agent.ask(None, "x")
    assert "desconocida" in llm.calls[1][-1]["content"]


def test_api_chat_endpoint(settings, make_container):
    llm = ScriptedLLM([LLMResponse(content="Hola equipo")])
    client = TestClient(create_app(settings, container=make_container(llm)))
    r = client.post("/api/chat", json={"message": "hola"})
    assert r.status_code == 200
    assert r.json()["answer"] == "Hola equipo"
    assert client.get("/api/overview").json()["total_chats"] == 2


def test_normalize_endpoint():
    assert normalize_endpoint("https://x.services.ai.azure.com/models") == "https://x.services.ai.azure.com/openai/v1/"
    assert normalize_endpoint("https://x.openai.azure.com/") == "https://x.openai.azure.com/openai/v1/"
    assert normalize_endpoint("https://x.openai.azure.com/openai/v1") == "https://x.openai.azure.com/openai/v1/"
    assert normalize_endpoint("https://x.services.ai.azure.com/api/projects/p1") == "https://x.services.ai.azure.com/openai/v1/"


def test_serves_index_but_not_env(settings, make_container):
    client = TestClient(create_app(settings, container=make_container()))
    assert "Buscador de conversaciones" in client.get("/").text
    assert client.get("/.env").status_code == 404


def test_adapters_implement_ports():
    from src.adapters.outbound.llm.aifoundry_llm import AIFoundryLLM
    from src.adapters.outbound.persistence.cached_repository import CachedDocumentRepository
    from src.adapters.outbound.persistence.local_reader import LocalFolderReader
    from src.adapters.outbound.persistence.sharepoint_reader import SharePointReader
    from src.adapters.outbound.session.in_memory_session_store import InMemorySessionStore
    from src.application.ports.outbound.llm import LLMPort
    from src.application.ports.outbound.repository import ConversationDataRepository, RawDocumentReader
    from src.application.ports.outbound.session_store import SessionStore

    assert issubclass(AIFoundryLLM, LLMPort)
    assert issubclass(CachedDocumentRepository, ConversationDataRepository)
    assert issubclass(LocalFolderReader, RawDocumentReader) and issubclass(SharePointReader, RawDocumentReader)
    assert issubclass(InMemorySessionStore, SessionStore)


def test_domain_and_application_do_not_depend_on_adapters():
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src"
    for layer in ("domain", "application"):
        for f in (src / layer).rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            assert "src.adapters" not in text, f"{f} importa un adaptador"
            assert "fastapi" not in text and "openai" not in text and "httpx" not in text, f"{f} importa un framework"
    for f in (src / "domain").rglob("*.py"):
        assert "src.application" not in f.read_text(encoding="utf-8"), f"{f}: el dominio no debe depender de la aplicación"
