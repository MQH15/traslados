"""Adaptador primario HTTP (FastAPI)."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    tools_used: list[dict[str, Any]]


def _container(request: Request):
    return request.app.state.container


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request) -> ChatResponse:
    try:
        result = _container(request).agent.ask(body.session_id, body.message)
    except Exception as exc:
        log.exception("Error al responder")
        raise HTTPException(status_code=502, detail=f"No se pudo obtener respuesta del agente: {exc}") from exc
    return ChatResponse(session_id=result.session_id, answer=result.answer, tools_used=result.tools_used)


@router.delete("/sessions/{session_id}")
def reset_session(session_id: str, request: Request) -> dict[str, str]:
    _container(request).agent.reset(session_id)
    return {"status": "ok"}


@router.get("/overview")
def overview(request: Request) -> dict[str, Any]:
    return _container(request).dashboard.overview()


@router.post("/refresh")
def refresh(request: Request) -> dict[str, Any]:
    return _container(request).dashboard.refresh()
