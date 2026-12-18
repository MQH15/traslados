"""Catálogo de herramientas que el modelo puede invocar (formato OpenAI tool calling)."""
from __future__ import annotations

import json
from typing import Any, Callable

from src.application.services.query_service import ConversationQueryService

_DATE = {"type": "string", "description": "Fecha en formato YYYY-MM-DD"}


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required or []},
        },
    }


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    _fn("resumen_general", "Indicadores generales: total de chats, estados, nodos finales, promesas de pago, citas, NPS. Úsala para preguntas globales.",
        {"fecha_desde": _DATE, "fecha_hasta": _DATE}),
    _fn("buscar_clientes", "Busca clientes en la base de gestión (du_customer_proc), que tiene un registro por cliente por día. Revisa todos los días y agrupa por cliente. Filtra por nombre, clasificación de riesgo, producto, segmento, prioridad, días de mora o rango de días de carga.",
        {"nombre": {"type": "string"}, "clasificacion": {"type": "string", "description": "Ej: Intencionado, Alto riesgo"},
         "producto": {"type": "string"}, "segmento": {"type": "string"}, "prioridad": {"type": "string", "description": "Ej: P1..P4"},
         "dias_mora_min": {"type": "integer"}, "dias_mora_max": {"type": "integer"},
         "tiene_chat": {"type": "boolean"}, "fecha_desde": _DATE, "fecha_hasta": _DATE, "limite": {"type": "integer"}}),
    _fn("ficha_cliente", "Ficha completa de un cliente por CIC o DNI: situación más reciente, historial día por día en la base de gestión (clasificación, mora, deudas, declaraciones), chats, citas, promesas de pago y NPS.",
        {"identificador": {"type": "string", "description": "CIC o DNI del cliente"}}, ["identificador"]),
    _fn("listar_chats", "Lista conversaciones con filtros. resultado puede ser promesa_de_pago, cita_con_asesor, acepto_paquete o sin_compromiso.",
        {"fecha_desde": _DATE, "fecha_hasta": _DATE, "estado": {"type": "string"}, "nodo_final": {"type": "string"},
         "cliente_cic": {"type": "string"},
         "resultado": {"type": "string", "enum": ["promesa_de_pago", "cita_con_asesor", "acepto_paquete", "sin_compromiso"]},
         "nps_min": {"type": "integer"}, "nps_max": {"type": "integer"}, "limite": {"type": "integer"}}),
    _fn("ver_conversacion", "Devuelve la transcripción completa de un chat (mensajes del cliente y del agente).",
        {"chat_id": {"type": "string"}}, ["chat_id"]),
    _fn("buscar_en_mensajes", "Busca texto dentro de los mensajes de todas las conversaciones (sin distinguir tildes ni mayúsculas).",
        {"texto": {"type": "string"}, "rol": {"type": "string", "enum": ["user", "assistant"], "description": "user = cliente, assistant = agente"},
         "fecha_desde": _DATE, "fecha_hasta": _DATE, "limite": {"type": "integer"}}, ["texto"]),
    _fn("motivos_no_pago", "Motivos de no pago que declararon los clientes en los chats.",
        {"fecha_desde": _DATE, "fecha_hasta": _DATE}),
    _fn("listar_citas", "Citas con asesor agendadas por el agente. Puede filtrar por fecha de creación o por fecha de la cita.",
        {"fecha_desde": _DATE, "fecha_hasta": _DATE, "cita_desde": _DATE, "cita_hasta": _DATE}),
    _fn("listar_promesas_pago", "Promesas de pago (PDP) registradas por el agente, con montos y cuotas.",
        {"fecha_desde": _DATE, "fecha_hasta": _DATE, "producto": {"type": "string"}}),
    _fn("estadisticas_nps", "Encuesta NPS: promedio, índice NPS, distribución y detalle por chat.",
        {"fecha_desde": _DATE, "fecha_hasta": _DATE}),
]


class ToolExecutor:
    """Traduce las llamadas del modelo a los casos de uso de consulta."""

    def __init__(self, queries: ConversationQueryService) -> None:
        q = queries
        self._handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "resumen_general": lambda a: q.overview(a.get("fecha_desde"), a.get("fecha_hasta")),
            "buscar_clientes": lambda a: q.search_customers(
                name=a.get("nombre"), classification=a.get("clasificacion"), product=a.get("producto"),
                segment=a.get("segmento"), priority=a.get("prioridad"), min_overdue_days=a.get("dias_mora_min"),
                max_overdue_days=a.get("dias_mora_max"), has_chat=a.get("tiene_chat"), date_from=a.get("fecha_desde"),
                date_to=a.get("fecha_hasta"), limit=a.get("limite") or 50),
            "ficha_cliente": lambda a: q.get_customer(a["identificador"]),
            "listar_chats": lambda a: q.list_chats(
                date_from=a.get("fecha_desde"), date_to=a.get("fecha_hasta"), state=a.get("estado"),
                last_node=a.get("nodo_final"), customer_cic=a.get("cliente_cic"), outcome=a.get("resultado"),
                min_nps=a.get("nps_min"), max_nps=a.get("nps_max"), limit=a.get("limite") or 50),
            "ver_conversacion": lambda a: q.get_chat_transcript(a["chat_id"]),
            "buscar_en_mensajes": lambda a: q.search_messages(
                a["texto"], sender=a.get("rol"), date_from=a.get("fecha_desde"), date_to=a.get("fecha_hasta"),
                limit=a.get("limite") or 30),
            "motivos_no_pago": lambda a: q.non_payment_reasons(a.get("fecha_desde"), a.get("fecha_hasta")),
            "listar_citas": lambda a: q.list_appointments(
                a.get("fecha_desde"), a.get("fecha_hasta"), a.get("cita_desde"), a.get("cita_hasta")),
            "listar_promesas_pago": lambda a: q.list_payment_promises(a.get("fecha_desde"), a.get("fecha_hasta"), a.get("producto")),
            "estadisticas_nps": lambda a: q.nps_stats(a.get("fecha_desde"), a.get("fecha_hasta")),
        }

    @property
    def definitions(self) -> list[dict[str, Any]]:
        return TOOL_DEFINITIONS

    def execute(self, name: str, arguments: dict[str, Any], max_chars: int = 30000) -> str:
        handler = self._handlers.get(name)
        if not handler:
            return json.dumps({"error": f"Herramienta desconocida: {name}"})
        try:
            result = handler(arguments)
        except (KeyError, ValueError, TypeError) as exc:
            result = {"error": f"Parámetros inválidos para {name}: {exc}"}
        text = json.dumps(result, ensure_ascii=False, default=str)
        if len(text) > max_chars:
            text = text[:max_chars] + ' ... [resultado truncado; usa filtros más específicos]"'
        return text
