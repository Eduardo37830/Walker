# Walker · arquitecto de mundos ficticios

Walker es un equipo local de agentes que construye mundos ficticios **coherentes**. El modelo imagina y el programa
garantiza la coherencia. Nada entra al canon sin pasar por validadores deterministas y por **tu** aprobación.

- **Agentes:** LangGraph, con supervisor, arquitecto, cronista, legislador, historiador, guardián y génesis.
- **Canon:** SQLite, con historial de cambios, snapshots `.walker` y ramas «¿qué pasaría si…?».
- **Validadores en código:** tiempo y anacronismos, ontología por género, leyes del mundo como JSON Logic, y
  solapes, duplicados y referencias.
- **Modelos:** locales en **LM Studio** (Qwen3.5 9B), con un adapter que también acepta APIs externas.
- **Interfaz:** React con cronoscopio, grafo, atlas y una hoja de cambios con aprobación humana.

## Documentación

| Recurso | Contenido |
| --- | --- |
| [Guía técnica](docs/guia-tecnica.md) | Vistas, tecnologías, modelos, agentes, datos persistentes y diagnóstico. |
| [Contrato de la API](docs/api.md) | Rutas REST, tipos y eventos SSE. |
| [Interfaz web](web/README.md) | Arranque, modo simulado y estructura del frontend. |
| [Ficha técnica](docs/ficha_tecnica.md) | Resultados de la evaluación y límites conocidos. |
| [Especificación de diseño](WALKER.md) | Requisitos, decisiones y alcance previsto. |
| [Video de demostración](Walker-demo.mp4) | Recorrido de 2 min 29 s con anotaciones en español. |

## Puesta en marcha (Windows)

Para el motor se requiere Python 3.12. Para la web, Vite requiere Node.js 20 desde la versión 20.19, o Node.js 22.12 o posterior. La configuración predeterminada usa LM Studio con un modelo de chat y otro de embeddings.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env                       # opcional: los valores por defecto usan LM Studio

lms server start
lms load qwen/qwen3.5-9b                     # y un modelo de embeddings, p. ej. nomic-embed-text-v1.5
python -m walker.cli salud                   # verifica proveedor, modelos y embeddings

python -m walker.cli semilla seeds\mundo_demo.json          # «El Mar Partido» (fantasía marítima)
python -m walker.cli semilla seeds\mundo_demo_scifi.json    # «La Red de Kepler» (ciencia ficción)

.\.venv\Scripts\uvicorn api.main:app --host 127.0.0.1 --port 8765  # API REST + SSE
```

En otra terminal, desde la raíz del repositorio, inicia la interfaz y abre `http://127.0.0.1:5173`.

```powershell
cd web
npm ci
npm run dev
```

Sin backend, la interfaz también corre contra datos simulados: `$env:VITE_MOCK='1'; npm run dev`.

## Línea de comandos

| Comando | Qué hace |
|---|---|
| `python -m walker.cli semilla <json> [--reemplazar]` | Crea un mundo desde una semilla, lo audita y lo indexa |
| `python -m walker.cli validar <mundo> [--rama r]` | Auditoría completa (ontología, leyes, tiempo, conflictos, huecos) |
| `python -m walker.cli reindexar <mundo>` | Reconstruye el índice vectorial (LanceDB) |
| `python -m walker.cli mundos` | Lista los mundos |
| `python -m walker.cli salud` | Estado del proveedor LLM |
| `python -m walker.cli chat <mundo> [--rama r]` | Conversación y aprobación de cambios desde la terminal |
| `python eval\run_eval.py [--rapido] [--genesis]` | Evaluación; guarda `data/eval/ultimo.json` (vista Evaluación) |

## Modelos

Toda llamada pasa por `walker/llm.py`. El formato es `proveedor:modelo` y los proveedores disponibles son
`lmstudio` (por defecto), `openai`, `openai_compat`, `anthropic`, `google` y `fake` (para pruebas).

- **Razonamiento de Qwen3.5:** `LLM_RAZONAMIENTO_*=none` lo apaga (unas 5 veces más rápido).
- **Salida JSON:** con `LLM_JSON_METODO=auto` (el valor por defecto) se usa gramática (`response_format`) desde el
  primer intento: con esquemas acotados es igual o más rápida que el modo prompt y casi siempre válida.
  `LLM_JSON_METODO=prompt` pide el JSON con el esquema en el prompt y deja la gramática para la corrección.
- **Validación:** toda salida estructurada se valida contra su esquema y tiene un intento de corrección. Los ids mal
  escritos (`e_nerea`, `Archipiélago Sur`) se reparan por código antes de validar.

## Pruebas

```powershell
.venv\Scripts\python -m pytest -q          # offline, con LLM guionado
.venv\Scripts\python -m pytest -q -m vivo  # contra LM Studio
.venv\Scripts\ruff check .
```

Las propuestas del chat pasan por el nodo `aplicar` tras una aprobación explícita y una validación final. Restaurar un snapshot por la API exige `{"accion": "aprobar"}` y crea un respaldo.

## Evaluación

`eval/contradicciones.jsonl` tiene 20 contradicciones sembradas (5 anacronismos, 5 solapes funcionales, 5 leyes y 5
semánticas) y 10 cambios válidos, repartidos en dos mundos. También están `preguntas_canon.jsonl` (15 preguntas) y
`genesis.jsonl` (8 premisas). `eval/extra.jsonl` agrupa casos de regresión de los validadores.

**Resultado sin LLM** (`--rapido`): el código detecta las 15 estructurales y **ninguna** de las 5 semánticas, sin
falsas alarmas. Las semánticas son trabajo de la revisión semántica del Guardián, y la ablación mide cuánto aporta cada
parte.

## Estructura

```
walker/            núcleo: config, adapter LLM, esquemas, estado, grafo, nodos, prompts, herramientas, CLI
  tools/           canon, ontología, tiempo, leyes, conflictos, snapshots, búsqueda, grafo, auditoría, referencias
  nodes/           un archivo por agente
api/               FastAPI: rutas REST de mundos y chat SSE (stream + resume)
web/               React 19 + Vite (ver web/README.md)
generos/           paquetes de género (YAML): tipos, predicados y dominios de ley
seeds/             mundos de demostración
eval/              conjuntos de evaluación y run_eval.py
tests/             pytest
```
