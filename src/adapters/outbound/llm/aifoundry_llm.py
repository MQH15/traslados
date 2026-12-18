"""Adaptador del LLMPort para modelos desplegados en Azure AI Foundry.

Usa la API v1 compatible con OpenAI que exponen los recursos de Foundry:
    https://<recurso>.services.ai.azure.com/openai/v1/
    https://<recurso>.openai.azure.com/openai/v1/
AIFOUNDRY_ENDPOINT puede venir con o sin el sufijo /openai/v1; se normaliza.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from openai import OpenAI

from src.application.ports.outbound.llm import LLMPort, LLMResponse, ToolCall

log = logging.getLogger(__name__)


def normalize_endpoint(endpoint: str) -> str:
    url = endpoint.strip().rstrip("/")
    if re.search(r"/openai/v1$", url):
        return url + "/"
    # Quita sufijos habituales copiados del portal (/models, /api/projects/<p>, /openai/deployments/...)
    url = re.sub(r"/(models|api/projects/[^/]+|openai(/deployments/.*)?)$", "", url)
    return url + "/openai/v1/"


class AIFoundryLLM(LLMPort):
    def __init__(self, endpoint: str, api_key: str, model: str, temperature: float | None = 0.2, timeout: float = 120.0) -> None:
        self._client = OpenAI(
            base_url=normalize_endpoint(endpoint),
            api_key=api_key,
            default_headers={"api-key": api_key},
            timeout=timeout,
        )
        self._model = model
        self._temperature = temperature

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        kwargs: dict[str, Any] = {"model": self._model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        if self._temperature is not None:
            kwargs["temperature"] = self._temperature
        try:
            completion = self._client.chat.completions.create(**kwargs)
        except Exception as exc:
            # Algunos modelos de razonamiento no aceptan temperature: se reintenta sin ella.
            if self._temperature is not None and "temperature" in str(exc).lower():
                log.info("El modelo no acepta temperature; se desactiva.")
                self._temperature = None
                kwargs.pop("temperature", None)
                completion = self._client.chat.completions.create(**kwargs)
            else:
                raise
        message = completion.choices[0].message
        calls = []
        for tc in message.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))
        return LLMResponse(content=message.content, tool_calls=calls)
