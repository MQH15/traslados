from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from src.adapters.inbound.http.routes import router
from src.bootstrap import build_container
from src.config import Settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None, container=None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Buscador de conversaciones", version="1.0.0")
    app.state.container = container or build_container(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    index_file = Path(__file__).resolve().parents[1] / "index.html"
    if index_file.is_file():
        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(index_file)

    return app

