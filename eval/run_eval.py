"""Corre la evaluación de Walker y guarda data/eval/ultimo.json (lo muestra la vista Evaluación).

    .venv\\Scripts\\python eval\\run_eval.py              # guardián + ablación + consultas
    .venv\\Scripts\\python eval\\run_eval.py --rapido     # solo el guardián (sin LLM, segundos)
    .venv\\Scripts\\python eval\\run_eval.py --genesis    # además, las 8 premisas de génesis (lento)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from walker.evaluacion import ejecutar  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rapido", action="store_true", help="solo el guardián determinista")
    p.add_argument("--sin-ablacion", action="store_true")
    p.add_argument("--sin-consultas", action="store_true")
    p.add_argument("--genesis", action="store_true")
    a = p.parse_args()
    r = ejecutar(ablacion=not (a.rapido or a.sin_ablacion), consultas=not (a.rapido or a.sin_consultas),
                 genesis=a.genesis and not a.rapido, progreso=lambda t: print("  ·", t, flush=True))
    g = r["guardian"]
    print(f"\nGuardián: {g['detectadas']}/{g['total']} (sensibilidad {g['sensibilidad']:.0%}, "
          f"IC95 {g['ic95'][0]:.0%}–{g['ic95'][1]:.0%}) · falsas alarmas {g['falsas_alarmas']}/{g['validos']}")
    for tipo, x in sorted(g["por_tipo"].items()):
        print(f"   {tipo:<16} {x['detectadas']}/{x['total']}")
    if r["ablacion"]:
        ab = r["ablacion"]
        print(f"Ablación (aciertos sobre {ab['total']}): código {ab['con_codigo']} · solo LLM {ab['solo_llm']}")
    if r["consultas"]:
        c, k = r["consultas"], r["costo"]
        print(f"Consultas: {c['correctas']}/{c['total']} correctas · citas todas válidas en {c['citas_validas']} · "
              f"{k['segundos_promedio']}s y {k['pasos_promedio']} pasos de media")
    if r.get("genesis"):
        print(f"Génesis: {r['genesis']['limpias']}/{r['genesis']['total']} llegan a aprobación sin errores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
