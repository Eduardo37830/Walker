"""Línea de comandos de Walker.

    python -m walker.cli semilla seeds/mundo_demo.json [--reemplazar]
    python -m walker.cli validar demo [--rama canon]
    python -m walker.cli reindexar demo
    python -m walker.cli mundos
    python -m walker.cli salud
    python -m walker.cli chat demo        # demo por consola (plan B sin interfaz)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from walker import llm as llm_mod
from walker.config import get_settings
from walker.store.db import Canon, dir_mundo, ruta_canon
from walker.tools.auditoria import auditar
from walker.tools.busqueda import reindexar
from walker.tools.canon import VistaCanon, cargar_semilla


def _reindexar(vista: VistaCanon) -> str:
    try:
        n = reindexar(vista, get_settings().data_dir, llm_mod.obtener().embeber)
        return f"{n} tarjetas indexadas"
    except Exception as e:  # noqa: BLE001 — sin embeddings, la búsqueda cae a léxica
        return f"índice vectorial omitido ({e}); la búsqueda usará solo léxico"


def _resumen_auditoria(vista: VistaCanon) -> int:
    rep = auditar(vista)
    errores = [h for h in rep["hallazgos"] if h["severidad"] == "error"]
    for h in rep["hallazgos"]:
        print(f"  [{h['severidad']}] {h['tipo']}: {h['descripcion']}")
    print(f"  {len(errores)} errores · {len(rep['hallazgos']) - len(errores)} avisos · {len(rep['huecos'])} huecos")
    return 1 if errores else 0


def cmd_semilla(a: argparse.Namespace) -> int:
    semilla = json.loads(Path(a.json).read_text(encoding="utf-8"))
    mundo_id = semilla["mundo"]["id"]
    if ruta_canon(mundo_id).exists():
        if not a.reemplazar:
            print(f"El mundo '{mundo_id}' ya existe. Usa --reemplazar para recrearlo.", file=sys.stderr)
            return 2
        shutil.rmtree(dir_mundo(mundo_id))
    canon = cargar_semilla(Path(a.json))
    vista = VistaCanon.desde_canon(canon)
    c = vista.conteos()
    print(f"Mundo '{vista.mundo['nombre']}' ({mundo_id}) creado: {c}")
    print(" ", _reindexar(vista))
    return _resumen_auditoria(vista)


def cmd_validar(a: argparse.Namespace) -> int:
    canon = Canon(ruta_canon(a.mundo, a.rama))
    if not canon.existe():
        print(f"No existe el mundo '{a.mundo}' (rama {a.rama}).", file=sys.stderr)
        return 2
    return _resumen_auditoria(VistaCanon.desde_canon(canon))


def cmd_reindexar(a: argparse.Namespace) -> int:
    print(_reindexar(VistaCanon.desde_canon(Canon(ruta_canon(a.mundo)))))
    return 0


def cmd_mundos(_: argparse.Namespace) -> int:
    base = Path(get_settings().data_dir) / "worlds"
    for d in sorted(base.glob("*/canon.sqlite")) if base.exists() else []:
        v = VistaCanon.desde_canon(Canon(d))
        print(f"{v.mundo['id']:<20} {v.mundo['nombre']:<30} {v.conteos()}")
    return 0


def cmd_salud(_: argparse.Namespace) -> int:
    informe = llm_mod.obtener().salud()
    print(json.dumps(informe, ensure_ascii=False, indent=2))
    return 0 if informe.get("ok") else 1


def _mostrar(evento: str, d: dict) -> None:
    if evento == "nodo_inicio":
        print(f"  ▸ {d['nodo']}", flush=True)
    elif evento == "nota":
        print(f"    {d['texto']}")
    elif evento == "hallazgo":
        print(f"    [{d['severidad']}] {d['descripcion']}")
    elif evento == "token":
        print(d["texto"], end="", flush=True)
    elif evento == "respuesta":
        print(f"\nWalker: {d['texto']}\n")
    elif evento == "error":
        print(f"  ✕ {d.get('nodo') or ''}: {d['mensaje']}")


def _hoja(pausa: dict) -> None:
    print(f"\n── {pausa['resumen']} ──")
    for c in pausa.get("propuesta") or []:
        print(f"  · {c['operacion']} {c['tipo_objeto']} {c['datos'].get('nombre') or c['datos'].get('id') or ''}"
              f" — {c.get('motivo', '')}")
    for cons in pausa.get("consecuencias") or []:
        print(f"  [{cons['indice']}] consecuencia: {cons['descripcion']}")
    for h in pausa.get("hallazgos") or []:
        print(f"  ! [{h['severidad']}] {h['descripcion']}")


def cmd_chat(a: argparse.Namespace) -> int:
    import uuid

    from langchain_core.messages import HumanMessage
    from langgraph.types import Command

    from walker.graph import construir_persistente, thread_id

    grafo = construir_persistente()
    cfg = {"configurable": {"thread_id": thread_id(a.mundo, a.rama, uuid.uuid4().hex[:8])}}
    print(f"Walker · mundo {a.mundo} (rama {a.rama}). Escribe tu pedido; 'salir' para terminar.\n")
    entrada: object = None
    while True:
        if entrada is None:
            texto = input("tú> ").strip()
            if texto.lower() in ("salir", "exit", "q"):
                return 0
            if not texto:
                continue
            entrada = {"messages": [HumanMessage(texto)], "mundo_id": a.mundo, "rama": a.rama}
        pausa = None
        for ch in grafo.stream(entrada, cfg, stream_mode=["updates", "custom"], version="v2"):
            if ch["type"] == "custom":
                _mostrar(ch["data"]["evento"], ch["data"]["datos"])
            elif "__interrupt__" in ch["data"]:
                pausa = ch["data"]["__interrupt__"][0].value
        entrada = None
        if pausa:
            _hoja(pausa)
            r = input("¿[a]probar, [e]ditar, [r]echazar? (a -0 2 descarta consecuencias) ").strip().split()
            accion = {"a": "aprobar", "e": "editar", "r": "rechazar"}.get((r or ["r"])[0][:1], "rechazar")
            descartadas = [int(x.lstrip("-")) for x in r[1:] if x.lstrip("-").isdigit()]
            decision: dict = {"accion": accion, "consecuencias_descartadas": descartadas}
            if accion == "editar":
                decision["nota"] = input("ajuste> ")
            entrada = Command(resume=decision)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="walker")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("semilla", help="crea un mundo desde un JSON de semilla")
    s.add_argument("json")
    s.add_argument("--reemplazar", action="store_true")
    s.set_defaults(fn=cmd_semilla)
    v = sub.add_parser("validar", help="audita un mundo completo")
    v.add_argument("mundo")
    v.add_argument("--rama", default="canon")
    v.set_defaults(fn=cmd_validar)
    r = sub.add_parser("reindexar", help="reconstruye el índice vectorial")
    r.add_argument("mundo")
    r.set_defaults(fn=cmd_reindexar)
    sub.add_parser("mundos", help="lista los mundos").set_defaults(fn=cmd_mundos)
    sub.add_parser("salud", help="estado del proveedor LLM").set_defaults(fn=cmd_salud)
    ch = sub.add_parser("chat", help="conversación por consola con aprobación humana")
    ch.add_argument("mundo")
    ch.add_argument("--rama", default="canon")
    ch.set_defaults(fn=cmd_chat)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
