from __future__ import annotations

from datetime import date
from typing import Any

from src.application.ports.outbound.repository import LOAD_DATE_FIELD
from src.domain.models import (
    Appointment, Chat, Customer, FinancialAccount, Message, NpsResponse, PaymentPromise,
)
from src.adapters.outbound.persistence.mappers import (
    DateParser, as_list, status_code, to_float, to_int, unwrap_extended_json,
)


def _load_date(raw: dict[str, Any]) -> date | None:
    value = raw.get(LOAD_DATE_FIELD)
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


class DocumentMapper:
    def __init__(self, tz_name: str) -> None:
        self.dates = DateParser(tz_name)

    def chat(self, raw: dict[str, Any]) -> Chat:
        d = unwrap_extended_json(raw)
        meta = d.get("metadata") or {}
        messages = []
        for m in d.get("messages") or []:
            outputs = (m.get("metadata") or {}).get("outputs") or {}
            messages.append(Message(
                sender=m.get("sender") or m.get("role") or "user",
                content=m.get("content") or "",
                timestamp=self.dates.utc(m.get("timestamp")),
                node=outputs.get("current_node"),
            ))
        last_version = None
        for m in reversed(d.get("messages") or []):
            outputs = (m.get("metadata") or {}).get("outputs") or {}
            last_version = outputs.get("agent_version") or last_version
            if last_version:
                break
        return Chat(
            chat_id=str(d.get("chat_id") or d.get("_id")),
            customer_cic=d.get("user_cic"),
            state=d.get("state"),
            created_at=self.dates.utc(d.get("created_at")),
            updated_at=self.dates.utc(d.get("updated_at")),
            messages=messages,
            non_payment_reasons=as_list(d.get("non_payment_reason")),
            accepted_package=d.get("accept_package"),
            last_node=meta.get("last_assistant_node") or meta.get("current_node"),
            end_type=meta.get("type_end"),
            nps_score=to_int(meta.get("nps_score")),
            agent_version=last_version,
            load_date=_load_date(d),
        )

    def appointment(self, raw: dict[str, Any]) -> Appointment:
        d = unwrap_extended_json(raw)
        client = d.get("client") or {}
        advisor = d.get("advisor") or {}
        return Appointment(
            appointment_id=str(d.get("_id")),
            chat_id=d.get("chat_id"),
            customer_cic=d.get("user_cic"),
            client_name=client.get("name"),
            type=d.get("type"),
            channel=d.get("channel"),
            scheduled_at=self.dates.local(d.get("scheduled_appointment")),
            comments=d.get("comments"),
            advisor_name=advisor.get("name"),
            created_at=self.dates.utc(d.get("created_at")),
            api_status_code=status_code(d.get("response")),
            load_date=_load_date(d),
        )

    def payment(self, raw: dict[str, Any]) -> PaymentPromise:
        d = unwrap_extended_json(raw)
        client = d.get("client") or {}
        accounts = [
            FinancialAccount(
                product_name=a.get("productName"),
                currency=(a.get("currency") or {}).get("name"),
                total_debt=to_float(a.get("totalDebtAmount")),
                overdue_debt=to_float(a.get("overdueDebtAmount")),
                debt_type=a.get("debtType"),
            )
            for a in d.get("financialAccounts") or []
        ]
        return PaymentPromise(
            promise_id=str(d.get("promiseId") or d.get("_id")),
            chat_id=d.get("chat_id"),
            client_name=client.get("name"),
            type=d.get("type"),
            channel=d.get("channel"),
            amount=to_float(d.get("amount")),
            debt_type=d.get("debtType"),
            start_date=self.dates.local(d.get("startDate")),
            end_date=self.dates.local(d.get("endDate")),
            comments=d.get("comments"),
            accounts=accounts,
            installments=[
                {"cuota": i.get("dueNumber"), "vence": str(i.get("expirationDate"))[:10], "monto": i.get("dueAmount")}
                for i in d.get("debtPlan") or []
            ],
            created_at=self.dates.utc(d.get("created_at") or d.get("creationDate")),
            api_status_code=status_code(d.get("response")),
            load_date=_load_date(d),
        )

    def nps(self, raw: dict[str, Any]) -> NpsResponse:
        d = unwrap_extended_json(raw)
        return NpsResponse(
            nps_id=str(d.get("_id")),
            chat_id=d.get("chat_id"),
            customer_cic=d.get("user_cic"),
            score=to_int(d.get("score")),
            campaign_name=d.get("campaign_name") or None,
            created_at=self.dates.utc(d.get("created_at")),
            load_date=_load_date(d),
        )

    def customer(self, raw: dict[str, Any]) -> Customer:
        d = unwrap_extended_json(raw)
        debts = []
        for i in (1, 2):
            amount = to_float(d.get(f"val_debt_amount_{i}"))
            if amount:
                account = str(d.get(f"account_number_{i}") or "")
                debts.append({
                    "moneda": d.get(f"val_currency{i}"),
                    "monto": amount,
                    "cuenta": ("****" + account[-4:]) if account else None,
                })
        return Customer(
            cic=str(d.get("cic") or d.get("_id")),
            name=d.get("user_name"),
            dni=d.get("dni"),
            phone=d.get("phone"),
            segment=d.get("segments"),
            classification=d.get("classification"),
            overdue_days=to_int(d.get("qty_overdue_days")),
            product=d.get("product"),
            customer_type=d.get("customer_type"),
            profile_quadrant=d.get("profile_quadrant"),
            priority=d.get("cod_customer_priority"),
            debts=debts,
            client_statements=as_list(d.get("client_statement_raw")),
            last_chat_id=d.get("chat_id") or None,
            last_chat_node=d.get("chat_last_assistant_node") or None,
            updated_at=self.dates.utc(d.get("updated_at")),
            load_date=_load_date(d),
        )
