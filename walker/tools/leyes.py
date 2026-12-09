"""Leyes del mundo como código (WALKER.md §11).

Un solo validador para cualquier dominio. Cada `ley.expresion` es JSON Logic:

- `{"si": C, "entonces": E}`: la ley se viola si C es verdadera y E no lo es.
- cualquier otra expresión: invariante, se viola si es falsa.

Contextos de evaluación (los arma el código, no el LLM):

- por **acción** de un evento tocado: `{uso, accion, actor, actor_tipo, evento: {id, anio, lugar_id}}`,
  donde `uso`/`accion` incluyen `objetivo_tipo` resuelto desde el canon;
- por **entidad** tocada (si la ley menciona `entidad.`): `{entidad: {..., tipo_raiz, edad_final}}`.

Operaciones de canon: `canon_existe`, `canon_hecho`, `vigente_en`, `edad_en`, `distancia`.
Nunca se usa `eval()`; un operador desconocido es un error de la ley, no del cambio.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable
from typing import Any

from walker.schemas import Hallazgo
from walker.tools.canon import VistaCanon
from walker.tools.tiempo import existe_en, lugares_contenidos, vigente


class ErrorLey(ValueError):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# Evaluador JSON Logic
# ─────────────────────────────────────────────────────────────────────────────


def verdadero(x: Any) -> bool:
    """Veracidad de JSON Logic: [] y "" son falsos; "0" es verdadero."""
    if isinstance(x, list):
        return len(x) > 0
    return bool(x)


def _num(x: Any) -> float:
    if x is None:
        return 0.0
    if isinstance(x, bool):
        return float(x)
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


def _resolver_var(datos: Any, ruta: Any, defecto: Any = None) -> Any:
    if ruta in (None, ""):
        return datos
    actual = datos
    for parte in str(ruta).split("."):
        if isinstance(actual, dict) and parte in actual:
            actual = actual[parte]
        elif isinstance(actual, list) and parte.isdigit() and int(parte) < len(actual):
            actual = actual[int(parte)]
        else:
            return defecto
    return defecto if actual is None and defecto is not None else actual


def _comparar(op: str, a: Any, b: Any) -> bool:
    if op in ("==", "==="):
        return a == b if op == "===" or type(a) is type(b) or a is None or b is None else _num(a) == _num(b)
    if op in ("!=", "!=="):
        return not _comparar("==" if op == "!=" else "===", a, b)
    x, y = (a, b) if isinstance(a, str) and isinstance(b, str) else (_num(a), _num(b))
    return {"<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y}[op]


OpCanon = Callable[[list[Any], dict[str, Any], "Evaluador"], Any]


class Evaluador:
    def __init__(self, ops_perezosas: dict[str, OpCanon] | None = None):
        self.ops_perezosas = ops_perezosas or {}

    def __call__(self, expr: Any, datos: dict[str, Any]) -> Any:
        return self.ev(expr, datos)

    def ev(self, expr: Any, datos: Any) -> Any:
        if isinstance(expr, list):
            return [self.ev(x, datos) for x in expr]
        if not isinstance(expr, dict) or len(expr) != 1:
            return expr
        op, args = next(iter(expr.items()))
        if not isinstance(args, list):
            args = [args]

        if op in self.ops_perezosas:
            return self.ops_perezosas[op](args, datos, self)
        if op == "var":
            vals = [self.ev(a, datos) for a in args]
            return _resolver_var(datos, vals[0] if vals else "", vals[1] if len(vals) > 1 else None)
        if op == "missing":
            return [k for k in (self.ev(a, datos) for a in args) if _resolver_var(datos, k) is None]
        if op == "and":
            v: Any = True
            for a in args:
                v = self.ev(a, datos)
                if not verdadero(v):
                    return v
            return v
        if op == "or":
            v = False
            for a in args:
                v = self.ev(a, datos)
                if verdadero(v):
                    return v
            return v
        if op == "if":
            i = 0
            while i + 1 < len(args):
                if verdadero(self.ev(args[i], datos)):
                    return self.ev(args[i + 1], datos)
                i += 2
            return self.ev(args[i], datos) if i < len(args) else None
        if op in ("some", "all", "none"):
            lista = self.ev(args[0], datos) or []
            resultados = [verdadero(self.ev(args[1], item)) for item in lista]
            if op == "some":
                return any(resultados)
            if op == "all":
                return bool(resultados) and all(resultados)
            return not any(resultados)

        vals = [self.ev(a, datos) for a in args]
        if op == "!":
            return not verdadero(vals[0])
        if op == "!!":
            return verdadero(vals[0])
        if op in ("==", "===", "!=", "!=="):
            return _comparar(op, vals[0], vals[1])
        if op in ("<", "<=", ">", ">="):
            if len(vals) == 3:  # entre: a < b < c
                return _comparar(op, vals[0], vals[1]) and _comparar(op, vals[1], vals[2])
            return _comparar(op, vals[0], vals[1])
        if op == "in":
            contenedor = vals[1]
            if isinstance(contenedor, str):
                return isinstance(vals[0], str) and vals[0] in contenedor
            return isinstance(contenedor, list) and vals[0] in contenedor
        if op == "+":
            return sum(_num(v) for v in vals)
        if op == "*":
            r = 1.0
            for v in vals:
                r *= _num(v)
            return r
        if op == "-":
            return -_num(vals[0]) if len(vals) == 1 else _num(vals[0]) - _num(vals[1])
        if op == "/":
            return _num(vals[0]) / _num(vals[1]) if _num(vals[1]) else math.nan
        if op == "%":
            return _num(vals[0]) % _num(vals[1]) if _num(vals[1]) else math.nan
        if op == "min":
            return min(_num(v) for v in vals) if vals else None
        if op == "max":
            return max(_num(v) for v in vals) if vals else None
        if op == "cat":
            return "".join("" if v is None else str(v) for v in vals)
        if op == "count":
            return len(vals[0] or [])
        raise ErrorLey(f"Operador desconocido en la ley: '{op}'")


def evaluar(expr: Any, datos: dict[str, Any], vista: VistaCanon | None = None) -> Any:
    """Evalúa una expresión JSON Logic (con operaciones de canon si se da una vista)."""
    return Evaluador(ops_canon(vista) if vista else None).ev(expr, datos)


# ─────────────────────────────────────────────────────────────────────────────
# Operaciones de canon
# ─────────────────────────────────────────────────────────────────────────────


def _anio_contexto(datos: dict[str, Any]) -> int | None:
    anio = _resolver_var(datos, "evento.anio")
    return anio if isinstance(anio, int) else None


def ops_canon(vista: VistaCanon) -> dict[str, OpCanon]:
    def hecho_vigente(s: Any, p: Any, o: Any, anio: int | None) -> bool:
        simetrico = vista.onto.predicados.get(p) is not None and vista.onto.predicados[p].simetrico
        for h in vista.hechos.values():
            if h["predicado"] != p:
                continue
            directo = h["sujeto_id"] == s and (o is None or h["objeto_id"] == o or h["valor"] == o)
            inverso = simetrico and h["objeto_id"] == s and (o is None or h["sujeto_id"] == o)
            if (directo or inverso) and (anio is None or vigente(h, anio)):
                return True
        return False

    def canon_hecho(args: list[Any], datos: dict[str, Any], ev: Evaluador) -> bool:
        vals = [ev.ev(a, datos) for a in args]
        s, p = vals[0], vals[1]
        o = vals[2] if len(vals) > 2 else None
        anio = vals[3] if len(vals) > 3 else _anio_contexto(datos)
        return hecho_vigente(s, p, o, anio)

    def canon_existe(args: list[Any], datos: dict[str, Any], ev: Evaluador) -> bool:
        tipo = ev.ev(args[0], datos)
        filtros: dict[str, Any] = {}
        anio = _anio_contexto(datos)
        for f in args[1:]:
            if not isinstance(f, dict):
                continue
            for k, v in f.items():
                valor = ev.ev(v, datos)
                if k == "vigente_en":
                    anio = valor
                else:
                    filtros[k] = valor
        for e in vista.entidades.values():
            if tipo and not vista.onto.es_a(e["tipo"], tipo):
                continue
            if anio is not None and not existe_en(e, anio):
                continue
            if all(hecho_vigente(e["id"], p, o, anio) for p, o in filtros.items()):
                return True
        return False

    def vigente_en(args: list[Any], datos: dict[str, Any], ev: Evaluador) -> bool:
        oid, anio = (ev.ev(a, datos) for a in args[:2])
        if oid in vista.hechos:
            return vigente(vista.hechos[oid], anio)
        return oid in vista.entidades and existe_en(vista.entidades[oid], anio)

    def edad_en(args: list[Any], datos: dict[str, Any], ev: Evaluador) -> int | None:
        eid, anio = (ev.ev(a, datos) for a in args[:2])
        e = vista.entidades.get(eid)
        if not e or e.get("nace_en") is None or anio is None:
            return None
        return anio - e["nace_en"]

    def distancia(args: list[Any], datos: dict[str, Any], ev: Evaluador) -> float | None:
        a, b = (vista.entidades.get(ev.ev(x, datos)) for x in args[:2])
        ca = a and a["atributos"].get("coordenadas")
        cb = b and b["atributos"].get("coordenadas")
        if not ca or not cb:
            return None
        return math.dist(ca, cb)

    return {"canon_hecho": canon_hecho, "canon_existe": canon_existe, "vigente_en": vigente_en,
            "edad_en": edad_en, "distancia": distancia}


# ─────────────────────────────────────────────────────────────────────────────
# Validación de leyes y de ontología sobre el estado resultante
# ─────────────────────────────────────────────────────────────────────────────


OPERADORES = {
    "var", "missing", "and", "or", "if", "some", "all", "none", "!", "!!", "==", "===", "!=", "!==",
    "<", "<=", ">", ">=", "in", "+", "*", "-", "/", "%", "min", "max", "cat", "count",
    "canon_hecho", "canon_existe", "vigente_en", "edad_en", "distancia",
}


def revisar_ley(expresion: Any) -> list[str]:
    """Operadores desconocidos en una expresión (vacío si la ley está bien formada)."""
    malos: list[str] = []

    def recorrer(x: Any, filtro: bool = False) -> None:
        if isinstance(x, list):
            for y in x:
                recorrer(y)
        elif isinstance(x, dict):
            if filtro or len(x) != 1:  # {"si":…, "entonces":…} o filtros de canon_existe
                for v in x.values():
                    recorrer(v)
                return
            op, args = next(iter(x.items()))
            if op not in OPERADORES:
                malos.append(op)
            for a in args if isinstance(args, list) else [args]:
                recorrer(a, filtro=(op == "canon_existe" and isinstance(a, dict)))

    recorrer(expresion)
    return malos


def _vars_de(expr: Any) -> set[str]:
    if isinstance(expr, list):
        return set().union(*(_vars_de(x) for x in expr)) if expr else set()
    if isinstance(expr, dict):
        salida: set[str] = set()
        for k, v in expr.items():
            if k == "var":
                ruta = v[0] if isinstance(v, list) and v else v
                if isinstance(ruta, str):
                    salida.add(ruta.split(".")[0])
            salida |= _vars_de(v)
        return salida
    return set()


def _cubre(vista: VistaCanon, alcance: dict[str, Any] | None, *, anio: int | None, lugar_id: str | None,
           actor_tipo: str | None) -> bool:
    if not alcance:
        return True
    if alcance.get("desde") is not None and (anio is None or anio < alcance["desde"]):
        return False
    if alcance.get("hasta") is not None and (anio is None or anio > alcance["hasta"]):
        return False
    if alcance.get("regiones"):
        if not lugar_id:
            return False
        if not any(lugar_id in lugares_contenidos(vista, r) for r in alcance["regiones"]):
            return False
    if alcance.get("tipos_actor") and (not actor_tipo or not vista.onto.es_alguno(actor_tipo, alcance["tipos_actor"])):
        return False
    return True


def _viola(evaluador: Evaluador, expresion: dict[str, Any], ctx: dict[str, Any]) -> bool:
    if isinstance(expresion, dict) and "si" in expresion and "entonces" in expresion:
        return verdadero(evaluador.ev(expresion["si"], ctx)) and not verdadero(evaluador.ev(expresion["entonces"], ctx))
    return not verdadero(evaluador.ev(expresion, ctx))


def contextos_de_accion(vista: VistaCanon, ids_tocados: list[str] | None) -> list[dict[str, Any]]:
    ctxs = []
    for ev in vista.eventos.values():
        if ids_tocados is not None and ev["entidad_id"] not in ids_tocados:
            continue
        for accion in ev["acciones"]:
            uso = {**accion, "objetivo_tipo": vista.tipo_de(accion.get("objetivo") or ""),
                   "actor_tipo": vista.tipo_de(accion.get("actor") or "")}
            ctxs.append({"uso": uso, "accion": uso, "actor": accion.get("actor"), "actor_tipo": uso["actor_tipo"],
                         "evento": {"id": ev["entidad_id"], "anio": ev["anio_inicio"], "lugar_id": ev["lugar_id"]}})
    return ctxs


def validar_leyes(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    """Evalúa cada ley contra las acciones y entidades tocadas cuyo alcance cubre la ley."""
    evaluador = Evaluador(ops_canon(vista))
    acciones = contextos_de_accion(vista, ids_tocados)
    hallazgos: list[Hallazgo] = []
    for ley in sorted(vista.leyes.values(), key=lambda l_: l_["id"]):
        malos = revisar_ley(ley["expresion"])
        if malos:
            if ids_tocados is None or ley["id"] in ids_tocados or ley.get("sistema_id") in ids_tocados:
                hallazgos.append(Hallazgo(
                    severidad="advertencia", tipo="ley", regla_o_hecho=ley["id"], afecta=[],
                    descripcion=f"La ley {ley['id']} usa operadores desconocidos ({', '.join(malos)}); "
                                "no se puede evaluar hasta corregirla.",
                ))
            continue
        raices = _vars_de(ley["expresion"])
        try:
            if raices & {"uso", "accion", "actor", "evento", "actor_tipo"}:
                for ctx in acciones:
                    ev_ctx = ctx["evento"]
                    if not _cubre(vista, ley["alcance"], anio=ev_ctx["anio"], lugar_id=ev_ctx["lugar_id"],
                                  actor_tipo=ctx["actor_tipo"]):
                        continue
                    if _viola(evaluador, ley["expresion"], ctx):
                        hallazgos.append(Hallazgo(
                            severidad="error", tipo="ley", regla_o_hecho=ley["id"],
                            afecta=[x for x in (ctx["actor"], ev_ctx["id"]) if x],
                            descripcion=f"{vista.nombre(ctx['actor'] or '')} en «{vista.nombre(ev_ctx['id'])}» "
                                        f"viola la ley {ley['id']}: {ley['descripcion']}",
                        ))
            if "entidad" in raices:
                for eid in (ids_tocados if ids_tocados is not None else list(vista.entidades)):
                    e = vista.entidades.get(eid)
                    if e is None:
                        continue
                    if not _cubre(vista, ley["alcance"], anio=e.get("nace_en"), lugar_id=None, actor_tipo=e["tipo"]):
                        continue
                    edad = (e["muere_en"] - e["nace_en"]) if e.get("muere_en") is not None and e.get(
                        "nace_en") is not None else None
                    ctx = {"entidad": {**e, "tipo_raiz": vista.onto.raiz(e["tipo"]), "edad_final": edad}}
                    if _viola(evaluador, ley["expresion"], ctx):
                        hallazgos.append(Hallazgo(
                            severidad="error", tipo="ley", regla_o_hecho=ley["id"], afecta=[eid],
                            descripcion=f"{e['nombre']} viola la ley {ley['id']}: {ley['descripcion']}",
                        ))
        except (ErrorLey, TypeError, KeyError, IndexError) as err:
            hallazgos.append(Hallazgo(
                severidad="advertencia", tipo="ley", regla_o_hecho=ley["id"], afecta=[],
                descripcion=f"La ley {ley['id']} no se pudo evaluar ({err}); revísala.",
            ))
    return hallazgos


def _palabras(texto: str) -> list[str]:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", sin_tildes.replace("_", " "))


def ley_nombrada(vista: VistaCanon, ley_id: str | None, texto: str) -> bool:
    """¿El texto nombra lo que la ley regula: su dominio, su sistema (nombre o id) o el tipo de ese sistema?

    Si el usuario lo nombró, es el pedido mismo el que viola la ley y reintentar no sirve; si no, la violación
    es un adorno del generador y vale la pena otro intento. Palabras completas: «mareas» no nombra «Marea Rota».
    """
    ley = vista.leyes.get(ley_id or "")
    if not ley:
        return False
    candidatos = [ley.get("dominio") or ""]
    sistema = vista.entidades.get(ley.get("sistema_id") or "")
    if sistema:
        candidatos += [sistema["nombre"], sistema["id"], sistema["tipo"]]
    palabras = set(_palabras(texto))
    return any((toks := _palabras(c)) and all(t in palabras for t in toks) for c in candidatos)


def validar_ontologia(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    """Tipos, atributos y firmas de predicados de lo tocado, sobre el estado resultante."""
    hallazgos: list[Hallazgo] = []
    for eid in (ids_tocados if ids_tocados is not None else list(vista.entidades)):
        if eid in vista.entidades:
            hallazgos += vista.onto.validar_entidad(vista.entidades[eid])
    for h in vista.hechos.values():
        if ids_tocados is None or h["id"] in ids_tocados:
            hallazgos += vista.onto.validar_hecho(h, vista.tipo_de)
    return hallazgos
