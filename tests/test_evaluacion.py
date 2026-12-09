"""La evaluación: IC de Wilson y la parte determinista del guardián (regresión de los validadores)."""

from __future__ import annotations

import pytest

from walker.evaluacion import evaluar_guardian, leer_jsonl, preparar_mundos, wilson


def test_wilson():
    assert wilson(0, 0) == (0.0, 0.0)
    bajo, alto = wilson(18, 20)
    assert bajo == pytest.approx(0.699, abs=0.002) and alto == pytest.approx(0.972, abs=0.002)
    assert wilson(20, 20)[1] == 1.0


def test_dataset_bien_formado():
    casos = leer_jsonl("contradicciones.jsonl")
    assert sum(not c["valido"] for c in casos) == 20 and sum(c["valido"] for c in casos) == 10
    assert len({c["id"] for c in casos}) == 30
    assert len(leer_jsonl("preguntas_canon.jsonl")) == 15 and len(leer_jsonl("genesis.jsonl")) == 8


def test_guardian_determinista_sin_falsas_alarmas(tmp_path):
    """El código detecta todo lo estructural; las 5 semánticas quedan para la revisión del LLM."""
    g, detalle = evaluar_guardian(preparar_mundos(tmp_path), leer_jsonl("contradicciones.jsonl"))
    perdidas = sorted(d["id"] for d in detalle if d["id"].startswith("C") and not d["detecta"])
    casos = {c["id"]: c for c in leer_jsonl("contradicciones.jsonl")}
    assert {casos[i]["tipo_esperado"] for i in perdidas} == {"semantica"} and len(perdidas) == 5
    assert g["falsas_alarmas"] == 0
    assert all(g["por_tipo"][t] == {"detectadas": 5, "total": 5} for t in ("anacronismo", "contradiccion", "ley"))


def test_detalle_dice_que_se_esperaba_y_si_bloquea(tmp_path, monkeypatch):
    """La tabla caso por caso se juzga con el dato sembrado, no con lo que el propio guardián encontró."""
    import walker.evaluacion as ev

    monkeypatch.setattr(ev, "juzgar_semantico", lambda canon, caso: 1 if caso["id"] in ("C11", "V01") else 0)
    casos = leer_jsonl("contradicciones.jsonl")
    g, detalle = evaluar_guardian(preparar_mundos(tmp_path), casos, semantica=True)
    filas = {d["id"]: d for d in detalle}
    c11, v01 = filas["C11"], filas["V01"]
    assert c11["valido"] is False and c11["tipo_esperado"] == "semantica"
    assert c11["detecta"] and not c11["bloquea"] and c11["avisos_semanticos"] == 1  # lo ve el LLM, no el código
    assert v01["valido"] is True and v01["tipo_esperado"] is None
    assert v01["detecta"] and not v01["bloquea"]  # un aviso en un válido no es falsa alarma
    assert g["falsas_alarmas"] == 0 and g["avisos_semanticos_en_validos"] == 1
    aciertos = sum((not d["bloquea"]) if d["valido"] else d["detecta"] for d in detalle)
    assert aciertos == 26  # las 4 semánticas sin aviso quedan como no detectadas


def test_casos_extra_detectados(tmp_path):
    g, _ = evaluar_guardian(preparar_mundos(tmp_path), leer_jsonl("extra.jsonl"))
    assert g["detectadas"] == g["total"] == 8
