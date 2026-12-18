"""Caso de uso principal: conversar con el agente analista."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from src.application.ports.inbound.use_cases import AgentAnswer, AskAgentUseCase
from src.application.ports.outbound.llm import LLMPort
from src.application.ports.outbound.session_store import SessionStore
from src.application.services.agent_tools import ToolExecutor

SYSTEM_PROMPT = """Eres "Buscador", un analista que ayuda al equipo de cobranzas a entender las conversaciones \
que el asistente virtual AINA tuvo con clientes por WhatsApp.

Tienes herramientas para consultar estas colecciones:
- chats: conversaciones completas, motivos de no pago, nodo donde terminó el flujo y NPS.
- appointments: citas con asesor agendadas durante el chat.
- payments: promesas de pago (PDP) registradas, con montos y fechas.
- nps: calificaciones de la encuesta de satisfacción (0 a 10).
- du_customer_proc: base de gestión de clientes (clasificación de riesgo, días de mora, producto, deudas).
  Los datos se cargan por día y un cliente puede aparecer en varios días: considera todo su historial
  (por ejemplo, cómo cambió su mora o clasificación) y no solo el último registro.

Reglas:
- Responde siempre en español, claro y directo. Usa tablas Markdown cuando compares varios registros.
- Nunca inventes datos: consulta las herramientas y basa tu respuesta solo en lo que devuelven.
- Si una consulta no devuelve resultados, dilo y sugiere otro filtro.
- Cita el chat_id cuando hables de una conversación concreta, para que el equipo pueda revisarla.
- Para analizar qué pasó en un chat, lee la transcripción con ver_conversacion.
- No muestres DNI, teléfonos ni números de cuenta completos.
- Hoy es {today} (zona horaria {tz}). Interpreta "hoy", "ayer" o "esta semana" con esa fecha.
"""


class AgentService(AskAgentUseCase):
    def __init__(
        self,
        llm: LLMPort,
        tools: ToolExecutor,
        sessions: SessionStore,
        timezone: str = "America/Lima",
        max_tool_rounds: int = 8,
        max_history_messages: int = 40,
    ) -> None:
        self._llm = llm
        self._tools = tools
        self._sessions = sessions
        self._tz = timezone
        self._max_rounds = max_tool_rounds
        self._max_history = max_history_messages

    def _system_message(self) -> dict[str, Any]:
        today = datetime.now(ZoneInfo(self._tz)).strftime("%A %Y-%m-%d")
        return {"role": "system", "content": SYSTEM_PROMPT.format(today=today, tz=self._tz)}

    def ask(self, session_id: str | None, question: str) -> AgentAnswer:
        session_id = session_id or str(uuid.uuid4())
        history = self._sessions.get(session_id)
        history.append({"role": "user", "content": question})

        working = [self._system_message(), *history[-self._max_history:]]
        tools_used: list[dict[str, Any]] = []
        answer = ""

        for _ in range(self._max_rounds):
            response = self._llm.complete(working, self._tools.definitions)
            if not response.tool_calls:
                answer = response.content or ""
                break
            working.append({
                "role": "assistant",
                "content": response.content,
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.name, "arguments": json.dumps(tc.arguments, ensure_ascii=False)}}
                    for tc in response.tool_calls
                ],
            })
            for tc in response.tool_calls:
                result = self._tools.execute(tc.name, tc.arguments)
                tools_used.append({"herramienta": tc.name, "parametros": tc.arguments})
                working.append({"role": "tool", "tool_call_id": tc.id, "content": result})
        else:
            answer = "No pude completar la consulta con las herramientas disponibles. Intenta una pregunta más específica."

        # Solo guardamos pregunta y respuesta final para mantener el historial liviano.
        history.append({"role": "assistant", "content": answer})
        self._sessions.save(session_id, history)
        return AgentAnswer(session_id=session_id, answer=answer, tools_used=tools_used)

    def reset(self, session_id: str) -> None:
        self._sessions.delete(session_id)
