from __future__ import annotations

from pathlib import Path

import pytest

from app.application.ports.llm import LLMResponse
from app.bootstrap import build_container
from app.config import Settings
from app.infrastructure.data_sources.local_reader import LocalFolderReader

# Usa la carpeta data/ del proyecto (copia local de la biblioteca de SharePoint)
FIXTURES = Path(__file__).resolve().parents[2] / "data"


class ScriptedLLM:
    """LLM falso: devuelve respuestas predefinidas y registra lo que recibió."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[list[dict]] = []

    def complete(self, messages, tools):
        self.calls.append(list(messages))
        return self.responses.pop(0)


@pytest.fixture
def settings() -> Settings:
    s = Settings()
    s.data_source = "local"
    s.local_data_path = str(FIXTURES)
    return s


@pytest.fixture
def make_container(settings):
    def _make(llm=None):
        return build_container(settings, llm=llm or ScriptedLLM([]), reader=LocalFolderReader(FIXTURES))
    return _make
