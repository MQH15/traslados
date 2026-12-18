"""Entidades del dominio. No dependen de ningún framework ni de la fuente de datos."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True)
class Message:
    sender: str  # "user" | "assistant"
    content: str
    timestamp: datetime | None
    node: str | None = None  # nodo del flujo del agente que respondió


@dataclass(frozen=True)
class Chat:
    chat_id: str
    customer_cic: str | None
    state: str | None
    created_at: datetime | None
    updated_at: datetime | None
    messages: list[Message]
    non_payment_reasons: list[str]
    accepted_package: bool | None
    last_node: str | None
    end_type: str | None
    nps_score: int | None
    agent_version: str | None = None
    load_date: date | None = None


@dataclass(frozen=True)
class Appointment:
    appointment_id: str
    chat_id: str | None
    customer_cic: str | None
    client_name: str | None
    type: str | None
    channel: str | None
    scheduled_at: datetime | None
    comments: str | None
    advisor_name: str | None
    created_at: datetime | None
    api_status_code: int | None
    load_date: date | None = None


@dataclass(frozen=True)
class FinancialAccount:
    product_name: str | None
    currency: str | None
    total_debt: float | None
    overdue_debt: float | None
    debt_type: str | None


@dataclass(frozen=True)
class PaymentPromise:
    promise_id: str
    chat_id: str | None
    client_name: str | None
    type: str | None
    channel: str | None
    amount: float | None
    debt_type: str | None
    start_date: datetime | None
    end_date: datetime | None
    comments: str | None
    accounts: list[FinancialAccount]
    installments: list[dict[str, Any]]
    created_at: datetime | None
    api_status_code: int | None
    load_date: date | None = None


@dataclass(frozen=True)
class NpsResponse:
    nps_id: str
    chat_id: str | None
    customer_cic: str | None
    score: int | None
    campaign_name: str | None
    created_at: datetime | None
    load_date: date | None = None


@dataclass(frozen=True)
class Customer:
    cic: str
    name: str | None
    dni: str | None
    phone: str | None
    segment: str | None
    classification: str | None
    overdue_days: int | None
    product: str | None
    customer_type: str | None
    profile_quadrant: str | None
    priority: str | None
    debts: list[dict[str, Any]]
    client_statements: list[str]
    last_chat_id: str | None
    last_chat_node: str | None
    updated_at: datetime | None
    load_date: date | None = None  # día de la base de gestión al que pertenece este registro


@dataclass
class DataSnapshot:
    """Fotografía de todas las colecciones en un momento dado."""

    chats: list[Chat] = field(default_factory=list)
    appointments: list[Appointment] = field(default_factory=list)
    payments: list[PaymentPromise] = field(default_factory=list)
    nps: list[NpsResponse] = field(default_factory=list)
    customers: list[Customer] = field(default_factory=list)
    loaded_at: datetime | None = None

    def customer_history(self, cic: str | None) -> list[Customer]:
        """Todos los registros de un cliente en la base de gestión, del día más antiguo al más reciente."""
        if not cic:
            return []
        return sorted((c for c in self.customers if c.cic == cic), key=lambda c: (c.load_date or date.min))

    def customer_by_cic(self, cic: str | None) -> Customer | None:
        """Registro más reciente del cliente."""
        history = self.customer_history(cic)
        return history[-1] if history else None

    def chat_by_id(self, chat_id: str) -> Chat | None:
        matches = [c for c in self.chats if c.chat_id == chat_id]
        return matches[-1] if matches else None

    @property
    def load_dates(self) -> list[date]:
        days = {e.load_date for group in (self.chats, self.appointments, self.payments, self.nps, self.customers)
                for e in group if e.load_date}
        return sorted(days)
