"""Respuesta final al usuario, con citas `[E:id]`, `[H:id]`, `[L:id]` validadas contra el canon."""

from __future__ import annotations

import re

from langchain_core.messages import AIMessage

from walker.nodes.comun import describir_mundo, emitir, errores, instrumentado, llm, prompt, vista_de
from walker.state import EstadoWalker
from walker.tools.canon import VistaCanon
from walker.tools.tiempo import calendario_de

RE_CITA = re.compile(r"\[(E|H|L):([^\]\s]+)\]")


def citas_validas(texto: str, vista: VistaCanon | None) -> list[dict]:
    salida, vistas = [], set()
    for tipo, cid in RE_CITA.findall(texto):
        if (tipo, cid) in vistas:
            continue
        vistas.add((tipo, cid))
        existe = vista is None or {"E": vista.entidades, "H": vista.hechos, "L": vista.leyes}[tipo].get(cid)
        if existe:
            salida.append({"tipo": tipo, "id": cid})
    return salida


def _texto_consulta(s: EstadoWalker, vista: VistaCanon) -> str:
    contexto = "\n\n".join(c["texto"] for c in s.get("contexto") or []) or "(el canon no tiene nada relevante)"
    anio = s.get("anio")
    sistema = prompt("responder", mundo=describir_mundo(vista), contexto=contexto,
                     anio=calendario_de(vista).a_calendario(anio) if anio is not None else "no especificado")
    return llm().generar("control", [("system", sistema), ("user", s.get("pedido") or "")],
                         al_token=lambda t: emitir("token", texto=t))


def _texto_fuera_de_alcance(s: EstadoWalker) -> str:
    return llm().generar("control", [
        ("system", "Eres Walker, arquitecto de mundos ORIGINALES. El pedido queda fuera de lo que haces "
                   "(o pide copiar un mundo, obra o personajes existentes). En 2 frases en español, explica "
                   "amablemente por qué y propone una alternativa original con un tono similar."),
        ("user", s.get("pedido") or ""),
    ])


def _texto_aplicado(s: EstadoWalker, vista: VistaCanon | None) -> str:
    ids = s.get("ids_aplicados") or []
    n = len(s.get("efectos") or []) or len(ids)
    citas = " ".join(f"[E:{i}]" for i in ids if vista and i in vista.entidades)[:600]
    snap = s.get("snapshot_previo")
    extra = f" Antes guardé el snapshot «{snap}» por si quieres deshacerlo." if snap else ""
    if s.get("intencion") == "genesis":
        return f"El mundo «{vista.mundo['nombre'] if vista else ''}» ya existe en el canon. {citas}".strip()
    rama = f" (rama {s.get('rama')})" if s.get("rama") not in (None, "canon") else ""
    return f"Apliqué {n} cambios al canon{rama}.{extra} Entidades tocadas: {citas or '—'}"


@instrumentado("responder")
def nodo(s: EstadoWalker) -> dict:
    vista = None
    try:
        vista = vista_de(s) if s.get("mundo_id") else None
    except ValueError:
        vista = None
    intencion = s.get("intencion")
    decision = s.get("decision_humana")

    if s.get("respuesta"):  # ya redactada por otro nodo (snapshots)
        texto = s["respuesta"]
    elif intencion == "consulta" and vista:
        texto = _texto_consulta(s, vista)
    elif intencion == "fuera_de_alcance":
        texto = _texto_fuera_de_alcance(s)
    elif decision == "aprobar" and s.get("error_aplicar"):
        texto = (f"No pude aplicar la propuesta y el canon no cambió: {s['error_aplicar']} "
                 "Pídeme que la ajuste o reformula el pedido.")
    elif decision == "aprobar":
        texto = _texto_aplicado(s, vista)
    elif decision == "rechazar":
        texto = "Descarté la propuesta; el canon no cambió."
    elif not (s.get("propuesta") or s.get("consecuencias")):
        errs = errores(s)
        texto = ("No encontré cambios que proponer para ese pedido."
                 + (f" Problemas: {'; '.join(e['descripcion'] for e in errs[:3])}" if errs else ""))
    else:
        texto = "Listo."

    citas = citas_validas(texto, vista)
    emitir("respuesta", texto=texto, citas=citas)
    return {"respuesta": texto, "citas": citas, "messages": [AIMessage(texto)]}
