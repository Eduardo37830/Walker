"""Ontólogo: propone tipos, predicados y leyes nuevos (incluida la traducción de leyes a JSON Logic)."""

from __future__ import annotations

from walker.nodes.arquitecto import _intentos, proponer
from walker.nodes.comun import instrumentado, nota, vista_de
from walker.state import EstadoWalker

INSTRUCCION = (
    "\nEste pedido cambia la ONTOLOGÍA o las LEYES del mundo. Puedes `crear tipo_entidad` (con `padre` existente), "
    "`crear predicado` y `crear ley`. Una ley lleva su descripción en lenguaje natural y su `expresion` en JSON "
    "Logic con la forma {\"si\": <condición>, \"entonces\": <exigencia>} sobre `uso.sistema`, `uso.costo` (lista), "
    "`uso.objetivo_tipo`, `uso.alcance_km`, `uso.destino`, `actor`, `accion.verbos` (lista) y `evento.anio`; "
    "o sobre `entidad.*` para invariantes de entidades. Operaciones extra: canon_hecho, canon_existe, vigente_en, "
    "edad_en. Ids de ley: L-xxx.\n"
)


@instrumentado("ontologo")
def nodo(s: EstadoWalker) -> dict:
    vista = vista_de(s)
    intentos = _intentos(s)
    s2 = {**s, "nota_humana": ((s.get("nota_humana") or "") + INSTRUCCION)}
    cambios = proponer(s2, vista, s.get("pedido") or "", propuesto_por="ontologo",
                       esquema=vista.onto.esquema_propuesta(incluir_leyes=True, incluir_ontologia=True))
    nota("ontologo", f"Propongo {len(cambios)} cambios a la ontología y las leyes.")
    return {"propuesta": cambios, "intentos": intentos, "consecuencias": []}
