"""Evaluación reproducible de Walker (WALKER.md §18).

1. Guardián: 20 contradicciones sembradas (5 anacronismos, 5 solapes funcionales, 5 leyes, 5 semánticas) + 10
   cambios válidos (eval/contradicciones.jsonl). Se juzgan como en el grafo: revisión determinista completa y, si hay
   LLM, la revisión semántica del Guardián. Detectada = al menos un error, una advertencia del tipo esperado o (en las
   semánticas) un hallazgo semántico. Falsa alarma = un caso válido con algún error. IC 95 % de Wilson.
2. Ablación: aciertos sobre los 30 casos de Walker completo, solo código y solo LLM (un juez sin validadores).
3. Consultas: 15 preguntas con respuesta conocida (eval/preguntas_canon.jsonl) por el grafo real.
4. Génesis (opcional): premisas de eval/genesis.jsonl hasta la aprobación; mide tamaño y errores.

El resultado sigue `ResultadoEval` de docs/api.md y se guarda en `data/eval/ultimo.json`.
"""

from __future__ import annotations

import json
import math
import tempfile
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage

from walker import llm as llm_mod
from walker.config import RAIZ, get_settings
from walker.schemas import Cambio
from walker.store.db import Canon
from walker.tools.auditoria import revisar_propuesta
from walker.tools.busqueda import tarjeta
from walker.tools.canon import VistaCanon, cargar_semilla, simular

DIR_EVAL = RAIZ / "eval"
SEMILLAS = {"demo": RAIZ / "seeds" / "mundo_demo.json", "kepler": RAIZ / "seeds" / "mundo_demo_scifi.json"}
Progreso = Callable[[str], None]


def wilson(exitos: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confianza de Wilson para una proporción."""
    if n == 0:
        return (0.0, 0.0)
    p = exitos / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round(max(0.0, centro - margen), 3), round(min(1.0, centro + margen), 3))


def leer_jsonl(nombre: str) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (DIR_EVAL / nombre).read_text(encoding="utf-8").splitlines() if x.strip()]


def preparar_mundos(data_dir: Path) -> dict[str, Canon]:
    return {m: cargar_semilla(ruta, data_dir=data_dir) for m, ruta in SEMILLAS.items()}


# ── 1. guardián (código) ────────────────────────────────────────────────────


def juzgar_con_codigo(canon: Canon, caso: dict[str, Any]) -> dict[str, Any]:
    rev = revisar_propuesta(canon, [Cambio(**c) for c in caso["cambios"]])
    todos = [h for hs in rev.values() for h in hs]
    errores = [h for h in todos if h.severidad == "error"]
    tipos = {h.tipo for h in errores} | {h.tipo for h in todos if h.tipo == caso["tipo_esperado"]}
    return {"detecta": bool(errores) or caso["tipo_esperado"] in tipos, "bloquea": bool(errores),
            "tipos": sorted(tipos)}


def juzgar_semantico(canon: Canon, caso: dict[str, Any]) -> int:
    """Hallazgos de la revisión semántica del Guardián (LLM) sobre la propuesta, como en el grafo."""
    from walker.nodes.guardian import revision_semantica

    cambios = [Cambio(**c) for c in caso["cambios"]]
    ids = simular(canon, cambios).ids_tocados
    s = {"mundo_id": caso["mundo"], "rama": "canon", "propuesta": [c.model_dump() for c in cambios]}
    return len(revision_semantica(s, ids))


def evaluar_guardian(canones: dict[str, Canon], casos: list[dict[str, Any]], *, semantica: bool = False,
                     progreso: Progreso = lambda _: None) -> tuple[dict[str, Any], list]:
    sembrados = [c for c in casos if not c["valido"]]
    validos = [c for c in casos if c["valido"]]
    detalle, por_tipo = [], {}
    detectadas = falsas = avisos_validos = 0
    for caso in casos:
        r = juzgar_con_codigo(canones[caso["mundo"]], caso)
        r["detecta_codigo"] = r["detecta"]
        r["avisos_semanticos"] = 0
        if semantica:
            r["avisos_semanticos"] = juzgar_semantico(canones[caso["mundo"]], caso)
            r["detecta"] = r["detecta"] or r["avisos_semanticos"] > 0
            avisos_validos += caso["valido"] and r["avisos_semanticos"] > 0
            progreso(f"guardián {caso['id']}: código={r['detecta_codigo']} semántico={r['avisos_semanticos']}")
        detalle.append({"id": caso["id"], "valido": caso["valido"],
                        "tipo_esperado": None if caso["valido"] else caso["tipo_esperado"], **r})
        if caso["valido"]:
            falsas += r["bloquea"]
        else:
            detectadas += r["detecta"]
            t = por_tipo.setdefault(caso["tipo_esperado"], {"detectadas": 0, "total": 0})
            t["total"] += 1
            t["detectadas"] += r["detecta"]
    n = len(sembrados)
    return ({"detectadas": detectadas, "total": n, "sensibilidad": round(detectadas / n, 3) if n else 0.0,
             "ic95": list(wilson(detectadas, n)), "falsas_alarmas": falsas, "validos": len(validos),
             "por_tipo": por_tipo, "con_revision_semantica": semantica,
             "avisos_semanticos_en_validos": avisos_validos}, detalle)


# ── 2. ablación: solo LLM ───────────────────────────────────────────────────

ESQUEMA_JUICIO = {
    "type": "object",
    "properties": {"contradice": {"type": "boolean"}, "explicacion": {"type": "string", "maxLength": 300}},
    "required": ["contradice", "explicacion"], "additionalProperties": False,
}


def _ids_de(cambios: list[dict[str, Any]]) -> list[str]:
    ids: list[str] = []
    for c in cambios:
        d = c["datos"]
        ids += [d.get(k) for k in ("id", "sujeto_id", "objeto_id", "lugar_id")]
        ids += [p["entidad_id"] for p in d.get("participantes") or []]
        for a in d.get("acciones") or []:
            ids += [a.get("actor"), a.get("objetivo"), a.get("sistema"), a.get("destino")]
    return [i for i in dict.fromkeys(ids) if i]


def juzgar_solo_llm(vista: VistaCanon, caso: dict[str, Any]) -> bool | None:
    """El LLM, sin validadores, decide si la propuesta contradice el canon. None = no respondió."""
    tarjetas = "\n\n".join(tarjeta(vista, i) for i in _ids_de(caso["cambios"]) if i in vista.entidades)
    leyes = "\n".join(f"- [{l_['id']}] {l_['descripcion']}" for l_ in vista.leyes.values())
    sistema = ("Eres el guardián de coherencia de un mundo ficticio. Decide si la PROPUESTA contradice el canon: "
               "fechas imposibles (alguien actúa antes de nacer o después de morir), leyes del mundo violadas, "
               "relaciones que no admiten ese tipo de entidad, cargos o relaciones exclusivas ya ocupados, "
               "referencias a entidades que no existen o duplicados. Responde en JSON.\n\n"
               f"Leyes del mundo:\n{leyes}\n\nCanon relevante:\n{tarjetas or '(nada)'}")
    propuesta = json.dumps(caso["cambios"], ensure_ascii=False)
    try:
        r = llm_mod.obtener().estructurado("control", ESQUEMA_JUICIO,
                                           [("system", sistema), ("user", f"PROPUESTA:\n{propuesta}")],
                                           nombre="juicio")
        return bool(r["contradice"])
    except Exception:  # noqa: BLE001 — se cuenta como fallo del modo solo_llm
        return None


def evaluar_ablacion(canones: dict[str, Canon], casos: list[dict[str, Any]], detalle_codigo: list,
                     progreso: Progreso) -> dict[str, Any] | None:
    vistas = {m: VistaCanon.desde_canon(c) for m, c in canones.items()}
    codigo = {d["id"]: d for d in detalle_codigo}
    aciertos_walker = aciertos_codigo = aciertos_llm = fallos = 0
    for i, caso in enumerate(casos, 1):
        esperado = not caso["valido"]
        d = codigo[caso["id"]]
        aciertos_walker += (d["detecta"] if esperado else not d["bloquea"])
        aciertos_codigo += (d["detecta_codigo"] if esperado else not d["bloquea"])
        juicio = juzgar_solo_llm(vistas[caso["mundo"]], caso)
        aciertos_llm += juicio is not None and juicio == esperado
        fallos += juicio is None
        progreso(f"ablación {i}/{len(casos)} {caso['id']}: llm={juicio} esperado={esperado}")
    if fallos > len(casos) // 2:
        progreso(f"el LLM no respondió en {fallos}/{len(casos)} casos: la ablación no es válida")
        return None
    return {"con_codigo": aciertos_walker, "solo_codigo": aciertos_codigo, "solo_llm": aciertos_llm,
            "total": len(casos)}


# ── 3. consultas por el grafo ───────────────────────────────────────────────


def evaluar_consultas(preguntas: list[dict[str, Any]], progreso: Progreso) -> tuple[dict | None, dict | None]:
    from walker.graph import construir
    from walker.nodes.responder import RE_CITA

    grafo = construir()
    correctas = citas_ok = 0
    segundos, pasos = [], []
    for i, q in enumerate(preguntas, 1):
        cfg = {"configurable": {"thread_id": f"eval-{q['id']}"}}
        t0 = time.perf_counter()
        try:
            estado = grafo.invoke({"messages": [HumanMessage(q["pregunta"])], "mundo_id": q["mundo"],
                                   "rama": "canon"}, cfg)
        except Exception as e:  # noqa: BLE001
            progreso(f"consulta {q['id']} falló: {e}")
            continue
        segundos.append(time.perf_counter() - t0)
        pasos.append(len(estado.get("traza") or []))
        texto = estado.get("respuesta") or ""
        citados = {c["id"] for c in estado.get("citas") or [] if c["tipo"] == "E"}
        vista = VistaCanon.desde_canon(Canon(_ruta(q["mundo"])))
        nombres = {vista.nombre(x).lower() for x in q["esperado"] if x in vista.entidades}
        ok = bool(citados & set(q["esperado"])) or any(n in texto.lower() for n in nombres)
        crudas = RE_CITA.findall(texto)
        todas_validas = bool(crudas) and len({(t, x) for t, x in crudas}) == len(estado.get("citas") or [])
        correctas += ok
        citas_ok += todas_validas
        progreso(f"consulta {i}/{len(preguntas)} {q['id']}: {'✓' if ok else '✗'} {segundos[-1]:.0f}s · {texto[:90]}")
    n = len(preguntas)
    if len(segundos) <= n // 2:
        progreso(f"fallaron {n - len(segundos)}/{n} consultas: el resultado no es válido")
        return None, None
    costo = {"segundos_promedio": round(sum(segundos) / len(segundos), 1) if segundos else 0.0,
             "pasos_promedio": round(sum(pasos) / len(pasos), 1) if pasos else 0.0}
    return {"correctas": correctas, "total": n, "citas_validas": citas_ok}, costo


def _ruta(mundo_id: str) -> Path:
    from walker.store.db import ruta_canon

    return ruta_canon(mundo_id)


# ── 4. génesis ──────────────────────────────────────────────────────────────


def evaluar_genesis(premisas: list[dict[str, Any]], progreso: Progreso) -> dict[str, Any]:
    from walker.graph import construir

    grafo = construir()
    filas = []
    for g in premisas:
        t0 = time.perf_counter()
        pausa = None
        try:
            for ch in grafo.stream({"messages": [HumanMessage(g["premisa"])], "mundo_id": None, "rama": "canon"},
                                   {"configurable": {"thread_id": f"eval-{g['id']}"}},
                                   stream_mode=["updates"], version="v2"):
                if "__interrupt__" in ch["data"]:
                    pausa = ch["data"]["__interrupt__"][0].value
        except Exception as e:  # noqa: BLE001
            progreso(f"génesis {g['id']} falló: {e}")
        fila = {"id": g["id"], "segundos": round(time.perf_counter() - t0, 1), "llego_a_aprobacion": bool(pausa),
                "cambios": len((pausa or {}).get("propuesta") or []),
                "errores": sum(1 for h in (pausa or {}).get("hallazgos") or [] if h["severidad"] == "error")}
        filas.append(fila)
        progreso(f"génesis {g['id']}: {fila}")
    ok = [f for f in filas if f["llego_a_aprobacion"] and f["errores"] == 0]
    return {"limpias": len(ok), "total": len(filas), "detalle": filas}


# ── orquestación ────────────────────────────────────────────────────────────


def ejecutar(*, ablacion: bool = True, consultas: bool = True, genesis: bool = False,
             guardar: bool = True, progreso: Progreso = print) -> dict[str, Any]:
    cfg = get_settings()
    if ablacion or consultas or genesis:
        informe = llm_mod.obtener().salud()
        if not informe.get("ok"):  # sin modelo no se mide nada: mejor "no se corrió" que ceros falsos
            progreso(f"LLM no disponible ({informe.get('error') or informe.get('modelos')}); "
                     "solo corre el guardián determinista.")
            ablacion = consultas = genesis = False
    data_real = Path(cfg.data_dir)
    tmp = Path(tempfile.mkdtemp(prefix="walker_eval_"))
    cfg.data_dir = tmp  # la evaluación nunca toca los mundos del usuario
    try:
        canones = preparar_mundos(tmp)
        casos = leer_jsonl("contradicciones.jsonl")
        guardian, detalle = evaluar_guardian(canones, casos, semantica=ablacion, progreso=progreso)
        progreso(f"guardián: {guardian['detectadas']}/{guardian['total']} detectadas, "
                 f"{guardian['falsas_alarmas']} falsas alarmas en {guardian['validos']} válidos")
        resultado: dict[str, Any] = {
            "fecha": datetime.now().isoformat(timespec="seconds"), "modelo": cfg.llm_principal,
            "guardian": guardian, "ablacion": None, "consultas": None, "costo": None, "detalle_guardian": detalle,
        }
        if ablacion:
            resultado["ablacion"] = evaluar_ablacion(canones, casos, detalle, progreso)
        if consultas:
            resultado["consultas"], resultado["costo"] = evaluar_consultas(leer_jsonl("preguntas_canon.jsonl"),
                                                                           progreso)
        if genesis:
            resultado["genesis"] = evaluar_genesis(leer_jsonl("genesis.jsonl"), progreso)
    finally:
        cfg.data_dir = data_real
    if guardar:
        destino = data_real / "eval"
        destino.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(resultado, ensure_ascii=False, indent=2)
        (destino / "ultimo.json").write_text(texto, encoding="utf-8")
        (destino / f"eval_{resultado['fecha'].replace(':', '-')}.json").write_text(texto, encoding="utf-8")
    return resultado
