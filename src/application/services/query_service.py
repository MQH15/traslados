"""Casos de uso de consulta sobre las conversaciones y colecciones relacionadas.

Todas las funciones devuelven estructuras simples (dict/list) listas para
serializarse a JSON y entregarse al modelo como resultado de una herramienta.
"""
from __future__ import annotations

import unicodedata
from collections import Counter
from datetime import date, datetime
from typing import Any

from src.application.ports.outbound.repository import ConversationDataRepository
from src.domain import nps as nps_rules
from src.domain.models import Chat, Customer, DataSnapshot


def _norm(text: str | None) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _parse_day(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value[:10])


def _in_range(dt: datetime | None, start: str | None, end: str | None) -> bool:
    d_from, d_to = _parse_day(start), _parse_day(end)
    if not d_from and not d_to:
        return True
    if dt is None:
        return False
    d = dt.date()
    return (not d_from or d >= d_from) and (not d_to or d <= d_to)


def _fmt(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else None


def _mask(value: str | None, visible: int = 3) -> str | None:
    if not value:
        return value
    return "*" * max(len(value) - visible, 0) + value[-visible:]


class ConversationQueryService:
    def __init__(self, repository: ConversationDataRepository, mask_pii: bool = True) -> None:
        self._repo = repository
        self._mask_pii = mask_pii

    # ------------------------------------------------------------------ helpers
    @property
    def _data(self) -> DataSnapshot:
        return self._repo.get_snapshot()

    def _customer_brief(self, customer: Customer | None) -> dict[str, Any] | None:
        if not customer:
            return None
        return {
            "cic": customer.cic,
            "nombre": customer.name,
            "clasificacion": customer.classification,
            "producto": customer.product,
            "dias_mora": customer.overdue_days,
            "segmento": customer.segment,
        }

    @staticmethod
    def _customer_for(data: DataSnapshot, cic: str | None, day: date | None) -> Customer | None:
        """Registro del cliente del mismo día del chat; si no hay, el más reciente."""
        history = data.customer_history(cic)
        same_day = [c for c in history if day and c.load_date == day]
        return (same_day or history or [None])[-1]

    def _history_row(self, c: Customer) -> dict[str, Any]:
        return {
            "dia": c.load_date.isoformat() if c.load_date else None,
            "clasificacion": c.classification,
            "dias_mora": c.overdue_days,
            "producto": c.product,
            "segmento": c.segment,
            "prioridad": c.priority,
            "cuadrante_perfil": c.profile_quadrant,
            "deudas": c.debts,
            "declaraciones_del_cliente": c.client_statements,
            "chat_id": c.last_chat_id,
            "nodo_final_chat": c.last_chat_node,
        }

    def _chat_outcome(self, data: DataSnapshot, chat: Chat) -> list[str]:
        outcome = []
        if any(p.chat_id == chat.chat_id for p in data.payments):
            outcome.append("promesa_de_pago")
        if any(a.chat_id == chat.chat_id for a in data.appointments):
            outcome.append("cita_con_asesor")
        if chat.accepted_package:
            outcome.append("acepto_paquete")
        if not outcome:
            outcome.append("sin_compromiso")
        return outcome

    def _chat_summary(self, data: DataSnapshot, chat: Chat) -> dict[str, Any]:
        customer = self._customer_for(data, chat.customer_cic, chat.load_date)
        return {
            "chat_id": chat.chat_id,
            "dia_carga": chat.load_date.isoformat() if chat.load_date else None,
            "cliente": self._customer_brief(customer) or {"cic": chat.customer_cic},
            "inicio": _fmt(chat.created_at),
            "fin": _fmt(chat.updated_at),
            "estado": chat.state,
            "mensajes": len(chat.messages),
            "nodo_final": chat.last_node,
            "tipo_cierre": chat.end_type,
            "nps": chat.nps_score,
            "motivos_no_pago": chat.non_payment_reasons,
            "resultado": self._chat_outcome(data, chat),
        }

    # ------------------------------------------------------------------ casos de uso
    def overview(self, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
        data = self._data
        chats = [c for c in data.chats if _in_range(c.created_at, date_from, date_to)]
        chat_ids = {c.chat_id for c in chats}
        payments = [p for p in data.payments if p.chat_id in chat_ids or (not chat_ids and _in_range(p.created_at, date_from, date_to))]
        appointments = [a for a in data.appointments if a.chat_id in chat_ids or (not chat_ids and _in_range(a.created_at, date_from, date_to))]
        scores = [n.score for n in data.nps if n.score is not None and _in_range(n.created_at, date_from, date_to)]
        reasons = Counter(r for c in chats for r in c.non_payment_reasons)
        dates = [c.created_at for c in chats if c.created_at]
        return {
            "periodo": {"desde": _fmt(min(dates)) if dates else None, "hasta": _fmt(max(dates)) if dates else None},
            "total_chats": len(chats),
            "chats_por_estado": dict(Counter(c.state or "desconocido" for c in chats)),
            "chats_por_nodo_final": dict(Counter(c.last_node or "desconocido" for c in chats)),
            "promesas_de_pago": len(payments),
            "monto_total_prometido": round(sum(p.amount or 0 for p in payments), 2),
            "citas_agendadas": len(appointments),
            "respuestas_nps": len(scores),
            "nps_promedio": round(sum(scores) / len(scores), 2) if scores else None,
            "indice_nps": nps_rules.nps_index(scores),
            "clientes_unicos_en_gestion": len({c.cic for c in data.customers}),
            "registros_de_gestion": len(data.customers),
            "dias_cargados": [d.isoformat() for d in data.load_dates],
            "motivos_no_pago_registrados": sum(reasons.values()),
            "datos_cargados_en": _fmt(data.loaded_at),
        }

    def search_customers(
        self,
        name: str | None = None,
        classification: str | None = None,
        product: str | None = None,
        segment: str | None = None,
        priority: str | None = None,
        min_overdue_days: int | None = None,
        max_overdue_days: int | None = None,
        has_chat: bool | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Busca en todos los registros diarios y agrupa por cliente."""
        d_from, d_to = _parse_day(date_from), _parse_day(date_to)
        matches: dict[str, list[Customer]] = {}
        for c in self._data.customers:
            if d_from and (not c.load_date or c.load_date < d_from):
                continue
            if d_to and (not c.load_date or c.load_date > d_to):
                continue
            if name and _norm(name) not in _norm(c.name):
                continue
            if classification and _norm(classification) not in _norm(c.classification):
                continue
            if product and _norm(product) not in _norm(c.product):
                continue
            if segment and _norm(segment) not in _norm(c.segment):
                continue
            if priority and _norm(priority) != _norm(c.priority):
                continue
            if min_overdue_days is not None and (c.overdue_days is None or c.overdue_days < min_overdue_days):
                continue
            if max_overdue_days is not None and (c.overdue_days is None or c.overdue_days > max_overdue_days):
                continue
            if has_chat is not None and bool(c.last_chat_id) != has_chat:
                continue
            matches.setdefault(c.cic, []).append(c)
        result = []
        for cic, records in matches.items():
            records.sort(key=lambda r: r.load_date or date.min)
            last = records[-1]
            result.append(self._customer_brief(last) | {
                "prioridad": last.priority,
                "dias_que_cumple_el_filtro": [r.load_date.isoformat() for r in records if r.load_date],
                "dias_en_gestion_total": len(self._data.customer_history(cic)),
                "chats": sorted({r.last_chat_id for r in records if r.last_chat_id}),
            })
        return {"total_clientes": len(result), "total_registros": sum(len(r) for r in matches.values()),
                "clientes": result[:limit]}

    def get_customer(self, identifier: str) -> dict[str, Any]:
        data = self._data
        ident = identifier.strip()
        match = next((c for c in data.customers if ident in (c.cic, c.dni)), None)
        cic = match.cic if match else ident
        history = data.customer_history(cic)
        chats = [c for c in data.chats if c.customer_cic == cic]
        chat_ids = {c.chat_id for c in chats} | {h.last_chat_id for h in history if h.last_chat_id}
        if not history and not chats:
            return {"error": f"No se encontró un cliente con CIC o DNI {identifier}"}
        info: dict[str, Any] = {"cic": cic}
        if history:
            last = history[-1]
            info = {
                "cic": last.cic,
                "nombre": last.name,
                "dni": _mask(last.dni) if self._mask_pii else last.dni,
                "telefono": _mask(last.phone) if self._mask_pii else last.phone,
                "tipo_cliente": last.customer_type,
                "primer_dia_en_gestion": history[0].load_date.isoformat() if history[0].load_date else None,
                "ultimo_dia_en_gestion": last.load_date.isoformat() if last.load_date else None,
                "dias_en_gestion": len(history),
                "situacion_mas_reciente": self._history_row(last),
            }
        return {
            "cliente": info,
            "historial_por_dia": [self._history_row(h) for h in history],
            "chats": [self._chat_summary(data, c) for c in chats],
            "citas": [self._appointment_dict(a) for a in data.appointments if a.customer_cic == cic or a.chat_id in chat_ids],
            "promesas_de_pago": [self._payment_dict(p) for p in data.payments if p.chat_id in chat_ids],
            "nps": [{"puntaje": n.score, "fecha": _fmt(n.created_at), "chat_id": n.chat_id} for n in data.nps if n.customer_cic == cic or n.chat_id in chat_ids],
        }

    def list_chats(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        state: str | None = None,
        last_node: str | None = None,
        customer_cic: str | None = None,
        outcome: str | None = None,
        min_nps: int | None = None,
        max_nps: int | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        data = self._data
        items = []
        for chat in sorted(data.chats, key=lambda c: c.created_at or datetime.min, reverse=True):
            if not _in_range(chat.created_at, date_from, date_to):
                continue
            if state and _norm(state) != _norm(chat.state):
                continue
            if last_node and _norm(last_node) not in _norm(chat.last_node):
                continue
            if customer_cic and chat.customer_cic != customer_cic:
                continue
            if min_nps is not None and (chat.nps_score is None or chat.nps_score < min_nps):
                continue
            if max_nps is not None and (chat.nps_score is None or chat.nps_score > max_nps):
                continue
            summary = self._chat_summary(data, chat)
            if outcome and outcome not in summary["resultado"]:
                continue
            items.append(summary)
        return {"total": len(items), "chats": items[:limit]}

    def get_chat_transcript(self, chat_id: str, max_messages: int = 200) -> dict[str, Any]:
        data = self._data
        chat = data.chat_by_id(chat_id)
        if not chat:
            return {"error": f"No existe el chat {chat_id}"}
        return {
            **self._chat_summary(data, chat),
            "transcripcion": [
                {"hora": _fmt(m.timestamp), "rol": "cliente" if m.sender == "user" else "agente", "texto": m.content, "nodo": m.node}
                for m in chat.messages[:max_messages]
            ],
        }

    def search_messages(
        self,
        text: str,
        sender: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 30,
    ) -> dict[str, Any]:
        words = [w for w in _norm(text).split() if w]
        hits = []
        for chat in self._data.chats:
            if not _in_range(chat.created_at, date_from, date_to):
                continue
            for m in chat.messages:
                if sender and m.sender != sender:
                    continue
                body = _norm(m.content)
                if all(w in body for w in words):
                    hits.append({
                        "chat_id": chat.chat_id,
                        "cliente_cic": chat.customer_cic,
                        "hora": _fmt(m.timestamp),
                        "rol": "cliente" if m.sender == "user" else "agente",
                        "texto": m.content,
                    })
        return {"total": len(hits), "coincidencias": hits[:limit]}

    def non_payment_reasons(self, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
        data = self._data
        rows = []
        for chat in data.chats:
            if chat.non_payment_reasons and _in_range(chat.created_at, date_from, date_to):
                customer = self._customer_for(data, chat.customer_cic, chat.load_date)
                rows.append({
                    "chat_id": chat.chat_id,
                    "cliente": customer.name if customer else chat.customer_cic,
                    "fecha": _fmt(chat.created_at),
                    "motivos": chat.non_payment_reasons,
                })
        return {"total_chats_con_motivo": len(rows), "motivos": rows}

    def _appointment_dict(self, a) -> dict[str, Any]:
        return {
            "id": a.appointment_id,
            "chat_id": a.chat_id,
            "cliente_cic": a.customer_cic,
            "cliente": a.client_name,
            "tipo": a.type,
            "canal": a.channel,
            "fecha_cita": _fmt(a.scheduled_at),
            "comentario": a.comments,
            "creada": _fmt(a.created_at),
            "registro_ok": a.api_status_code in (200, 201) if a.api_status_code else None,
        }

    def list_appointments(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        scheduled_from: str | None = None,
        scheduled_to: str | None = None,
    ) -> dict[str, Any]:
        items = [
            self._appointment_dict(a)
            for a in self._data.appointments
            if _in_range(a.created_at, date_from, date_to) and _in_range(a.scheduled_at, scheduled_from, scheduled_to)
        ]
        return {"total": len(items), "citas": items}

    def _payment_dict(self, p) -> dict[str, Any]:
        return {
            "id": p.promise_id,
            "chat_id": p.chat_id,
            "cliente": p.client_name,
            "tipo": p.type,
            "monto": p.amount,
            "tipo_deuda": p.debt_type,
            "productos": [a.product_name for a in p.accounts],
            "moneda": next((a.currency for a in p.accounts if a.currency), None),
            "desde": _fmt(p.start_date),
            "hasta": _fmt(p.end_date),
            "cuotas": p.installments,
            "comentario": p.comments,
            "creada": _fmt(p.created_at),
            "registro_ok": p.api_status_code in (200, 201) if p.api_status_code else None,
        }

    def list_payment_promises(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        product: str | None = None,
    ) -> dict[str, Any]:
        items = []
        for p in self._data.payments:
            if not _in_range(p.created_at, date_from, date_to):
                continue
            if product and not any(_norm(product) in _norm(a.product_name) for a in p.accounts):
                continue
            items.append(self._payment_dict(p))
        return {
            "total": len(items),
            "monto_total": round(sum(i["monto"] or 0 for i in items), 2),
            "promesas": items,
        }

    def nps_stats(self, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
        responses = [n for n in self._data.nps if n.score is not None and _in_range(n.created_at, date_from, date_to)]
        scores = [n.score for n in responses]
        return {
            "respuestas": len(scores),
            "promedio": round(sum(scores) / len(scores), 2) if scores else None,
            "indice_nps": nps_rules.nps_index(scores),
            "distribucion": dict(sorted(Counter(scores).items())),
            "por_categoria": dict(Counter(nps_rules.classify(s) for s in scores)),
            "detalle": [
                {"chat_id": n.chat_id, "cliente_cic": n.customer_cic, "puntaje": n.score,
                 "categoria": nps_rules.classify(n.score), "fecha": _fmt(n.created_at)}
                for n in responses
            ],
        }
