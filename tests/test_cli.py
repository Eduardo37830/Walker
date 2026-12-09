"""CLI: cargar semillas, auditar y listar mundos."""

from __future__ import annotations

from walker import cli
from walker import llm as llm_mod
from walker.config import RAIZ, Settings, get_settings
from walker.llm import AdaptadorLLM


def test_semilla_validar_y_mundos(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    llm_mod.establecer(AdaptadorLLM(Settings(LLM_PRINCIPAL="fake:x", EMBEDDINGS="fake:hash")))
    try:
        semilla = str(RAIZ / "seeds" / "mundo_demo.json")
        assert cli.main(["semilla", semilla]) == 0
        assert "0 errores" in capsys.readouterr().out
        assert cli.main(["semilla", semilla]) == 2  # ya existe y no se pidió --reemplazar
        assert cli.main(["semilla", semilla, "--reemplazar"]) == 0
        assert cli.main(["validar", "demo"]) == 0
        assert cli.main(["validar", "no_existe"]) == 2
        capsys.readouterr()
        assert cli.main(["mundos"]) == 0
        assert "El Mar Partido" in capsys.readouterr().out
    finally:
        llm_mod.establecer(None)
