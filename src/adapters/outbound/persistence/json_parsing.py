from __future__ import annotations

import json
from typing import Any


def parse_json_documents(text: str) -> list[dict[str, Any]]:
    """Acepta un documento JSON, un arreglo JSON (mongoexport --jsonArray) o JSON Lines."""
    text = text.lstrip("\ufeff").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(data, list):
        return [d for d in data if isinstance(d, dict)]
    return [data] if isinstance(data, dict) else []
