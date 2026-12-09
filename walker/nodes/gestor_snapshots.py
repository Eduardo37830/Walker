"""Gestor de snapshots: crear, listar, comparar y restaurar (restaurar pide aprobación con `interrupt`)."""

from __future__ import annotations

from langgraph.types import interrupt

from walker.config import get_settings
from walker.nodes.comun import emitir, instrumentado, llm, nota, prompt
from walker.state import EstadoWalker
from walker.tools.snapshots import ErrorSnapshot, GestorSnapshots

ESQUEMA = {
    "type": "object",
    "properties": {
        "accion": {"enum": ["crear", "listar", "comparar", "restaurar"]},
        "nombre": {"type": "string"}, "nota": {"type": "string"},
        "ref": {"type": ["string", "null"]}, "ref_b": {"type": ["string", "null"]},
    },
    "required": ["accion", "nombre", "nota", "ref", "ref_b"],
    "additionalProperties": False,
}


def _resumen_diff(d: dict) -> str:
    partes = []
    for clave in ("entidades", "hechos", "leyes"):
        x = d[clave]
        if x["añadidas"] or x["eliminadas"] or x["modificadas"]:
            partes.append(f"{clave}: +{len(x['añadidas'])} −{len(x['eliminadas'])} ~{len(x['modificadas'])}")
    return "; ".join(partes) or "sin diferencias"


@instrumentado("gestor_snapshots")
def nodo(s: EstadoWalker) -> dict:
    rama = s.get("rama") or "canon"
    gestor = GestorSnapshots(s["mundo_id"], data_dir=get_settings().data_dir)
    lista = gestor.listar(rama)
    texto_lista = "\n".join(f"- {m['snapshot_id']} · {m['nombre']}{' (auto)' if m['automatico'] else ''}"
                            for m in lista[:15]) or "(ninguno)"
    orden = llm().estructurado("control", ESQUEMA, [("system", prompt("gestor", snapshots=texto_lista)),
                                                    ("user", s.get("pedido") or "")], nombre="snapshot")
    ids = {m["snapshot_id"] for m in lista}
    try:
        if orden["accion"] == "crear":
            m = gestor.crear(orden["nombre"] or "manual", orden["nota"], rama=rama)
            respuesta = f"Guardé el snapshot «{m['nombre']}» ({m['snapshot_id']}): {m['conteos']['entidades']} " \
                        f"entidades, {m['conteos']['hechos']} hechos."
        elif orden["accion"] == "listar":
            respuesta = "Snapshots de esta rama:\n" + texto_lista
        elif orden["accion"] == "comparar":
            a = orden["ref"] if orden["ref"] in ids else (lista[0]["snapshot_id"] if lista else None)
            b = orden["ref_b"] if orden["ref_b"] in ids else "actual"
            if not a:
                raise ErrorSnapshot("No hay snapshots para comparar.")
            respuesta = f"Entre {a} y {b}: {_resumen_diff(gestor.comparar(a, b, rama))}."
        else:
            ref = orden["ref"] if orden["ref"] in ids else None
            if not ref:
                raise ErrorSnapshot("No encontré el snapshot que quieres restaurar.")
            diff = gestor.comparar(ref, "actual", rama)
            decision = interrupt({
                "tipo": "restaurar_snapshot", "rama": rama, "resumen": f"Restaurar «{ref}»: {_resumen_diff(diff)}.",
                "propuesta": [], "efectos": [], "consecuencias": [], "hallazgos": [], "snapshot_id": ref,
                "pregunta": "¿Restauro este snapshot? Antes guardaré el estado actual.",
            })
            if (decision or {}).get("accion") == "aprobar":
                respaldo = gestor.restaurar(ref, rama)
                emitir("aplicado", snapshot_id=respaldo["snapshot_id"], ids_tocados=[], mundo_id=s["mundo_id"])
                respuesta = f"Restauré «{ref}». El estado anterior quedó en «{respaldo['snapshot_id']}»."
            else:
                respuesta = "No restauré nada; el canon sigue igual."
    except ErrorSnapshot as e:
        respuesta = str(e)
    nota("gestor_snapshots", respuesta.split("\n")[0])
    return {"respuesta": respuesta}
