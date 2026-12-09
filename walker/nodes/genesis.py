"""Génesis: premisa libre → géneros, tono, escala, calendario, ontología, leyes y canon semilla."""

from __future__ import annotations

import re
import unicodedata

from walker.nodes.arquitecto import _intentos, proponer
from walker.nodes.comun import emitir, instrumentado, llm, nota, prompt, vista_de
from walker.schemas import ID_ENTIDAD
from walker.state import EstadoWalker
from walker.store.db import ruta_canon
from walker.tools.ontologia import listar_paquetes


def _esquema_meta(paquetes: list[str]) -> dict:
    era = {"type": "object", "properties": {
        "nombre": {"type": "string"}, "abrev": {"type": "string", "maxLength": 4},
        "inicio_absoluto": {"type": "integer"}, "fin_absoluto": {"type": ["integer", "null"]}},
        "required": ["nombre", "abrev", "inicio_absoluto", "fin_absoluto"], "additionalProperties": False}
    return {
        "type": "object",
        "properties": {
            "nombre": {"type": "string"}, "id": {"type": "string", "pattern": ID_ENTIDAD},
            "generos": {"type": "array", "items": {"enum": [p for p in paquetes if p != "base"]},
                        "minItems": 1, "maxItems": 3},
            "tono": {"type": "string"}, "escala": {"type": "string"},
            "calendario": {"type": "object", "properties": {
                "nombre": {"type": "string"}, "eras": {"type": "array", "items": era, "minItems": 1, "maxItems": 4}},
                "required": ["nombre", "eras"], "additionalProperties": False},
        },
        "required": ["nombre", "id", "generos", "tono", "escala", "calendario"],
        "additionalProperties": False,
    }


def _id_libre(base: str) -> str:
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9_]+", "_", base).strip("_")[:40] or "mundo"
    candidato, n = base, 1
    while ruta_canon(candidato).exists():
        n += 1
        candidato = f"{base}_{n}"
    return candidato


@instrumentado("genesis")
def nodo(s: EstadoWalker) -> dict:
    premisa = s.get("pedido") or ""
    mundo_nuevo = s.get("mundo_nuevo")
    if not mundo_nuevo:
        paquetes = listar_paquetes()
        lista = "\n".join(f"- {p['id']}: {p['descripcion']}" for p in paquetes if p["id"] != "base")
        nota("genesis", "Leo la premisa y elijo géneros, tono y escala…")
        meta = llm().estructurado("creativo", _esquema_meta([p["id"] for p in paquetes]),
                                  [("system", prompt("genesis", premisa=premisa, paquetes=lista)),
                                   ("user", premisa)], nombre="genesis")
        mundo_nuevo = {
            "mundo": {"id": _id_libre(meta["id"] or meta["nombre"]), "nombre": meta["nombre"], "premisa": premisa,
                      "generos": list(dict.fromkeys(meta["generos"])), "tono": meta["tono"],
                      "escala": meta["escala"]},
            "calendario": {"nombre": meta["calendario"]["nombre"], "eras": meta["calendario"]["eras"]},
        }
        emitir("genesis", **mundo_nuevo)
        nota("genesis", f"«{meta['nombre']}»: {', '.join(meta['generos'])} · tono {meta['tono']}.")

    s2 = {**s, "mundo_nuevo": mundo_nuevo}
    vista = vista_de(s2)
    intentos = _intentos(s)
    nota("genesis", "Pueblo el mundo con su canon inicial…")
    cambios = proponer(s2, vista, premisa, plantilla="genesis_semilla", propuesto_por="genesis",
                       esquema=vista.onto.esquema_propuesta(incluir_leyes=True, incluir_ontologia=True))
    nota("genesis", f"Propongo {len(cambios)} piezas para el canon inicial.")
    return {"mundo_nuevo": mundo_nuevo, "propuesta": cambios, "intentos": intentos, "consecuencias": []}
