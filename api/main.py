"""Aplicación FastAPI de Walker.

    .venv\\Scripts\\uvicorn api.main:app --reload --host 127.0.0.1 --port 8765
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import chat, deps
from api.rutas import mundos
from walker import llm as llm_mod
from walker.graph import construir_persistente
from walker.tools.ontologia import listar_paquetes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def crear_app(grafo=None) -> FastAPI:
    """`grafo` inyectable (pruebas); por defecto, el grafo con checkpoints en SQLite."""

    @asynccontextmanager
    async def vida(app: FastAPI):
        app.state.grafo = grafo if grafo is not None else construir_persistente()
        yield

    app = FastAPI(title="Walker", version="1.0", lifespan=vida)
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(mundos.router)
    app.include_router(chat.router)

    @app.get("/salud")
    def salud() -> dict[str, Any]:
        try:
            informe = llm_mod.obtener().salud()
        except Exception as e:  # noqa: BLE001
            informe = {"ok": False, "error": str(e), "modelos": {}}
        return {"ok": bool(informe.get("ok")), "llm": informe, "mundos": len(deps.mundos())}

    @app.get("/paquetes")
    def paquetes() -> list[dict[str, Any]]:
        return listar_paquetes()

    @app.get("/eval/ultimo")
    def eval_ultimo() -> dict[str, Any] | None:
        ruta = deps.data_dir() / "eval" / "ultimo.json"
        return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None

    return app


app = crear_app()
