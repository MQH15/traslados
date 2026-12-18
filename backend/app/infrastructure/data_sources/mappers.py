"""Convierte documentos crudos (tal como los guarda MongoDB) en entidades del dominio."""
from __future__ import annotations

import ast
import re
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo


def unwrap_extended_json(value: Any) -> Any:
    """Soporta exportaciones de Mongo en Extended JSON ({"$date": ...}, {"$oid": ...})."""
    if isinstance(value, dict):
        if len(value) == 1:
            key, inner = next(iter(value.items()))
            if key in ("$oid", "$numberLong", "$numberInt", "$numberDecimal", "$numberDouble"):
                return inner if key == "$oid" else float(inner) if "." in str(inner) else int(inner)
            if key == "$date":
                return inner.get("$numberLong") if isinstance(inner, dict) else inner
        return {k: unwrap_extended_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [unwrap_extended_json(v) for v in value]
    return value


class DateParser:
    """Las fechas técnicas (created_at, updated_at, timestamps) vienen en UTC;
    las fechas de negocio (cita, vigencia de la promesa) vienen en hora local."""

    def __init__(self, tz_name: str) -> None:
        self.tz = ZoneInfo(tz_name)

    def _parse(self, value: Any) -> datetime | None:
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
        text = str(value).strip().replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            return None

    def utc(self, value: Any) -> datetime | None:
        dt = self._parse(value)
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(self.tz).replace(tzinfo=None)

    def local(self, value: Any) -> datetime | None:
        dt = self._parse(value)
        if dt is None:
            return None
        if dt.tzinfo is not None:
            dt = dt.astimezone(self.tz)
        return dt.replace(tzinfo=None)


_STATUS_RE = re.compile(r"statusCode=(\d+)")


def status_code(response: Any) -> int | None:
    if isinstance(response, dict):
        code = response.get("statusCode") or response.get("status_code")
        return int(code) if code else None
    match = _STATUS_RE.search(str(response or ""))
    return int(match.group(1)) if match else None


def to_int(value: Any) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def as_list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    text = str(value).strip()
    if text.startswith("["):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, list):
                return [str(v) for v in parsed if v]
        except (ValueError, SyntaxError):
            pass
    return [text]
