from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.application.ports.llm import LLMResponse, ToolCall
from app.infrastructure.llm.aifoundry import normalize_endpoint
from app.main import create_app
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
