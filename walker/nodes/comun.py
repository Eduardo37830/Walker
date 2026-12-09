"""Utilidades compartidas por los nodos: instrumentación SSE, acceso al canon, prompts y simulación."""

from __future__ import annotations

import functools
import hashlib
import json
import re
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain_core.messages import BaseMessage
from langgraph.config import get_stream_writer
from langgraph.errors import GraphBubbleUp

from walker import llm as llm_mod
from walker.schemas import Cambio, Hallazgo, Mundo
from walker.state import EstadoWalker
from walker.store.db import Canon, ruta_canon
from walker.tools.canon import Simulacion, VistaCanon, crear_mundo, simular
from walker.tools.ontologia import Ontologia

DIR_PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


# ─────────────────────────────────────────────────────────────────────────────
# Eventos hacia la interfaz (stream_mode="custom")
# ─────────────────────────────────────────────────────────────────────────────


def emitir(evento: str, **datos: Any) -> None:
    """Envía un evento SSE (docs/api.md). Fuera de un stream es una operación nula."""
    try:
        escritor = get_stream_writer()
    except Exception:  # noqa: BLE001 — fuera de un contexto de LangGraph
        return
    escritor({"evento": evento, "datos": datos})


def nota(nodo: str, texto: str) -> None:
    emitir("nota", nodo=nodo, texto=texto)


def instrumentado(nombre: str) -> Callable:
    """Emite `nodo_inicio`/`nodo_fin` y agrega una entrada a `traza` (WALKER.md §21)."""

    def decorador(fn: Callable[[EstadoWalker], dict]) -> Callable[[EstadoWalker], dict]:
        @functools.wraps(fn)
        def envoltura(s: EstadoWalker) -> dict:
            emitir("nodo_inicio", nodo=nombre, ts=time.time())
            t0 = time.perf_counter()
            ok = True
            try:
                salida = fn(s) or {}
                return salida
            except GraphBubbleUp:  # interrupt(): el nodo se pausa, no falla
                ok = None
                raise
            except Exception as e:
                ok = False
                emitir("error", nodo=nombre, mensaje=str(e))
                raise
            finally:
                ms = int((time.perf_counter() - t0) * 1000)
                if ok is not None:
                    emitir("nodo_fin", nodo=nombre, ms=ms, ok=ok)
                if ok and not isinstance(salida.get("traza"), str):  # str = marcador REINICIAR
                    traza = salida.setdefault("traza", [])
                    if not any(t.get("nodo") == nombre for t in traza):
                        traza.append({"nodo": nombre, "ms": ms})

        return envoltura

    return decorador


# ─────────────────────────────────────────────────────────────────────────────
# Canon del hilo
# ─────────────────────────────────────────────────────────────────────────────


def _ruta_genesis(mundo_nuevo: dict[str, Any]) -> Path:
    base = Path(tempfile.gettempdir()) / "walker_genesis"
    clave = re.sub(r"[^a-z0-9_]", "_", mundo_nuevo["mundo"]["id"])
    huella = hashlib.sha256(json.dumps(mundo_nuevo, sort_keys=True).encode()).hexdigest()[:12]
    return base / f"{clave}_{huella}.sqlite"


def canon_de(s: EstadoWalker) -> Canon:
    """Canon sobre el que trabaja el hilo. En génesis, un canon temporal con la ontología propuesta."""
    if s.get("mundo_nuevo"):
        ruta = _ruta_genesis(s["mundo_nuevo"])
        if not ruta.exists():
            mn = s["mundo_nuevo"]
            onto = Ontologia.desde_paquetes(mn["mundo"].get("generos", []))
            crear_mundo(Mundo(**mn["mundo"]), ontologia=onto, calendario=mn.get("calendario"), ruta=ruta)
        return Canon(ruta)
    if not s.get("mundo_id"):
        raise ValueError("No hay mundo activo: crea uno con Génesis o elige uno existente.")
    canon = Canon(ruta_canon(s["mundo_id"], s.get("rama") or "canon"))
    if not canon.existe():
        raise ValueError(f"El mundo '{s['mundo_id']}' (rama {s.get('rama') or 'canon'}) no existe.")
    return canon


def vista_de(s: EstadoWalker) -> VistaCanon:
    return VistaCanon.desde_canon(canon_de(s))


def cambios_de(s: EstadoWalker, incluir_descartadas: bool = True) -> list[Cambio]:
    """Propuesta principal + cambios de las consecuencias (sin las descartadas, si se pide)."""
    descartadas = set() if incluir_descartadas else set(s.get("consecuencias_descartadas") or [])
    cambios = [Cambio(**c) for c in s.get("propuesta") or []]
    for cons in s.get("consecuencias") or []:
        if cons["indice"] not in descartadas:
            cambios += [Cambio(**c) for c in cons.get("cambios", [])]
    return cambios


def simular_estado(s: EstadoWalker) -> Simulacion:
    return simular(canon_de(s), cambios_de(s))


def hallazgos(lista: list[Hallazgo]) -> list[dict]:
    vistos: set[tuple] = set()
    salida = []
    for h in lista:
        clave = (h.tipo, h.descripcion)
        if clave not in vistos:
            vistos.add(clave)
            salida.append(h.model_dump())
    return salida


def errores(s: EstadoWalker) -> list[dict]:
    return [h for h in (s.get("contradicciones") or []) + (s.get("violaciones_ley") or [])
            if h["severidad"] == "error"]


# ─────────────────────────────────────────────────────────────────────────────
# Prompts y LLM
# ─────────────────────────────────────────────────────────────────────────────


@functools.lru_cache
def _plantilla(nombre: str) -> str:
    return (DIR_PROMPTS / f"{nombre}.md").read_text(encoding="utf-8")


def prompt(nombre: str, **variables: Any) -> str:
    texto = _plantilla(nombre)
    for k, v in variables.items():
        texto = texto.replace("{{" + k + "}}", str(v))
    return texto


def llm() -> llm_mod.AdaptadorLLM:
    return llm_mod.obtener()


def historial(s: EstadoWalker, n: int = 6) -> list[tuple[str, str]]:
    """Últimos mensajes de la conversación como (rol, texto), sin el último del usuario."""
    msgs: list[BaseMessage] = list(s.get("messages") or [])[:-1]
    salida = []
    for m in msgs[-n:]:
        rol = "user" if m.type == "human" else "assistant"
        texto = m.content if isinstance(m.content, str) else str(m.content)
        salida.append((rol, texto[:800]))
    return salida


def ultimo_mensaje(s: EstadoWalker) -> str:
    msgs = list(s.get("messages") or [])
    for m in reversed(msgs):
        if m.type == "human":
            return m.content if isinstance(m.content, str) else str(m.content)
    return s.get("pedido") or ""


def describir_mundo(vista: VistaCanon) -> str:
    m = vista.mundo
    eras = ""
    if vista.calendario:
        eras = "; ".join(f"{e['nombre']} ({e['abrev']}): año absoluto {e['inicio_absoluto']} = 0 {e['abrev']}"
                         for e in vista.calendario.get("eras", []))
    return (f"Mundo: {m.get('nombre')} · géneros: {', '.join(m.get('generos') or []) or '—'} · "
            f"tono: {m.get('tono') or '—'} · escala: {m.get('escala') or '—'}\n"
            f"Premisa: {m.get('premisa') or '—'}\n"
            f"Calendario: años absolutos enteros. {eras}")


def describir_leyes(vista: VistaCanon) -> str:
    if not vista.leyes:
        return "(sin leyes)"
    return "\n".join(f"- [L:{l_['id']}] ({l_['dominio']}, sistema {l_.get('sistema_id') or '—'}) {l_['descripcion']}"
                     for l_ in sorted(vista.leyes.values(), key=lambda x: x["id"]))


def resumen_cambio(c: dict[str, Any]) -> str:
    d = c["datos"]
    relacion = f"{d.get('sujeto_id')} {d.get('predicado')} {d.get('objeto_id') or d.get('valor')}"
    obj = d.get("nombre") or d.get("id") or relacion
    return f"{c['operacion']} {c['tipo_objeto']} {obj}"
