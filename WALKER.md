# Walker · Arquitecto de mundos ficticios

> Sistema multiagente local que construye, mantiene y versiona mundos ficticios de gran escala de cualquier género (fantasía, ciencia ficción, cyberpunk, aventura marítima, horror cósmico…): personajes, culturas, deidades, especies, tecnologías, eventos, catástrofes y sus leyes, con canon verificable, línea de tiempo, snapshots y aprobación humana.
>
> Proyecto final · Demo Day · Microcredencial *Modelos de lenguaje e IA generativa* · Universidad de Caldas
> Autor: Eduardo José Villamil Arce · Entrega: miércoles 9 de diciembre de 2026, 23:59

> **Cambio respecto al diseño original (3 dic 2026):** los modelos corren en **LM Studio** (API compatible con OpenAI en `localhost:1234`), no en Ollama, a través de un adapter multi-proveedor (`walker/llm.py`) que también admite APIs externas. Afecta a §4, §6, §7, §20 y §23.

---

## Índice

1. [Visión y alcance](#1-visión-y-alcance)
2. [Principios de diseño](#2-principios-de-diseño)
3. [Capacidades de Walker](#3-capacidades-de-walker)
4. [Stack tecnológico](#4-stack-tecnológico)
5. [Estructura del repositorio](#5-estructura-del-repositorio)
6. [Instalación (Windows)](#6-instalación-windows)
7. [Configuración](#7-configuración)
8. [Modelo de datos](#8-modelo-de-datos)
9. [Línea de tiempo y calendarios](#9-línea-de-tiempo-y-calendarios)
10. [Arquitectura del grafo (LangGraph)](#10-arquitectura-del-grafo-langgraph)
11. [Agentes y herramientas](#11-agentes-y-herramientas)
12. [RAG y búsqueda](#12-rag-y-búsqueda)
13. [Snapshots, ramas y copias de seguridad](#13-snapshots-ramas-y-copias-de-seguridad)
14. [Interfaz](#14-interfaz)
15. [Seguridad y límites](#15-seguridad-y-límites)
16. [Evaluación](#16-evaluación)
17. [Pruebas](#17-pruebas)
18. [Plan de trabajo hasta el Demo Day](#18-plan-de-trabajo-hasta-el-demo-day)
19. [Guion del video (2:30)](#19-guion-del-video-230)
20. [Riesgos y plan B](#20-riesgos-y-plan-b)
21. [Convenciones de código](#21-convenciones-de-código)
22. [Instrucciones para asistentes de código](#22-instrucciones-para-asistentes-de-código)
23. [Referencias](#23-referencias)

---

## 1. Visión y alcance

**Problema.** Un mundo ficticio de la escala de una saga épica tiene cientos de entidades, miles de hechos y siglos de historia. Un LLM por sí solo se contradice, olvida quién murió, rompe las reglas de su propia magia o tecnología y no puede deshacer cambios. Los autores terminan manteniendo "biblias" manuales que se desincronizan.

**Solución.** Walker es un estudio de construcción de mundos donde:

- el **canon es un grafo de conocimiento verificable** (SQLite + NetworkX), no texto suelto;
- un **equipo de agentes** propone, valida y propaga cambios;
- el **código hace cumplir** leyes del mundo, fechas y coherencia; el LLM solo propone y redacta;
- **nada entra al canon sin aprobación humana** (`interrupt` de LangGraph);
- **es agnóstico de género**: cada mundo trae su propia ontología (tipos de entidad, relaciones, atributos) y sus propias leyes (magia, tecnología, física, poderes, economía, política), generadas y validadas al crearlo;
- todo cambio queda **registrado y versionado** con snapshots, ramas "¿y si…?" y restauración.

### Dentro del alcance (v1, Demo Day)

- Mundos de **cualquier género y escala**: fantasía épica, ciencia ficción dura, space opera, cyberpunk, postapocalíptico, aventura marítima de archipiélagos, horror cósmico, steampunk, mitológico, ucronía, superhéroes, y mezclas entre ellos.
- **Ontología dinámica por mundo**: tipos de entidad, relaciones y atributos definidos por el mundo, no por el código.
- **Leyes del mundo** verificables por código en cualquier dominio (magia, tecnología, física, poderes, biología, economía, política).
- Crear y consultar entidades, eventos, relaciones, culturas, deidades/cosmologías y leyes.
- Línea de tiempo con calendarios propios, hechos con vigencia y detección de anacronismos.
- Detección de contradicciones y validación de leyes del mundo.
- Propagación de consecuencias (efecto mariposa).
- Snapshots manuales y automáticos, restaurar, comparar, ramas y exportar/importar `.walker`.
- Interfaz web propia (React) con conversación, agentes en vivo, aprobación con vista previa, cronoscopio, grafo temporal, atlas e historial de snapshots.

### Fuera del alcance (v1)

- **Generación de imágenes o mapas** (decisión explícita del autor).
- Narrativa larga (escribir capítulos), voz, multiusuario, nube.
- Ajuste fino de modelos.

---

## 2. Principios de diseño

1. **El LLM propone, el programa decide.** Toda validación crítica (fechas, reglas, contradicciones estructurales, permisos) es código determinista. El LLM explica y redacta. *(Lección de las misiones 06 y 07: un modelo pequeño no es fiable como mecanismo de control.)*
2. **Canon como fuente de verdad.** Toda respuesta factual sobre el mundo cita entradas del canon (`[E:vaelm]`, `[H:0231]`). Si no está en el canon, Walker lo dice.
3. **Humano en el ciclo para todo cambio al canon.** Proponer es libre; escribir requiere aprobación.
4. **Todo es reversible.** Snapshot automático antes de cada escritura; restaurar siempre es posible.
5. **Trazabilidad.** Cada cambio registra qué, por qué, qué agente lo propuso, quién lo aprobó y desde qué snapshot.
6. **Local primero.** Todo corre en el portátil (RTX 4060 Laptop, 8 GB VRAM) con LM Studio. Sin claves de API obligatorias; el adapter admite APIs externas como opción.
7. **Agnóstico de género.** El código no conoce "magia", "naves" ni "dioses": conoce *tipos*, *relaciones*, *leyes* y *tiempo*. El género vive en datos (ontología y paquetes de género), nunca en `if genero == ...`.
8. **Originalidad.** Walker crea mundos originales; se niega a copiar mundos existentes y ofrece alternativas con un tono similar.

---

## 3. Capacidades de Walker

Prioridad: **P0** = imprescindible para el video · **P1** = deseable · **P2** = si sobra tiempo.

### Género y ontología (dinamismo)

| Capacidad | Prioridad |
|---|---|
| **Génesis**: a partir de una premisa libre, Walker propone género(s), tono, escala, ontología y leyes base del mundo; el usuario aprueba | P0 |
| Ontología por mundo: tipos de entidad con su JSON Schema de atributos, predicados permitidos y su cardinalidad | P0 |
| Paquetes de género combinables (fantasía, sci-fi, cyberpunk, marítimo, horror cósmico, …) como punto de partida editable | P0 |
| Leyes del mundo en cualquier dominio (magia, tecnología, física, poderes, economía, política) con el mismo validador | P0 |
| Evolución de la ontología: agregar un tipo o predicado nuevo pasa por aprobación y migra los datos | P1 |
| Mundos mixtos (p. ej. fantasía + tecnología perdida) y géneros por región | P1 |
| Múltiples escalas espaciales: multiverso → plano → sistema estelar → planeta/archipiélago → región → ciudad | P1 |
| Varios calendarios en el mismo mundo (por cultura o planeta) con conversión | P1 |

### Crear

| Capacidad | Prioridad |
|---|---|
| Entidades con ficha estructurada según la ontología del mundo (personaje, lugar, facción, cultura, deidad, especie, nave, corporación, IA, artefacto, idioma, … lo que el mundo defina) | P0 |
| Eventos con fecha, causas, participantes y consecuencias | P0 |
| Sistemas de leyes: magia, tecnologías, poderes, física alterada; fuente, costo, límites, prohibiciones (reglas verificables) | P0 |
| Generación en paralelo (fan-out con `Send`): p. ej. "crea 5 culturas del archipiélago" se reparte en 5 ramas del grafo y se consolida | P1 |
| Culturas: religión, costumbres, economía, conflictos internos | P1 |
| Panteones y cosmologías (dominios, mitos, relaciones entre deidades) | P1 |
| Crecimiento por zoom (universo → mundo → región → ciudad → personaje) | P2 |

### Línea de tiempo

| Capacidad | Prioridad |
|---|---|
| Hechos con vigencia (`valido_desde`, `valido_hasta` en años del mundo) | P0 |
| Cronología filtrable por era, región, facción o personaje | P0 |
| Detección de anacronismos (muertos que actúan, ciudades antes de fundarse, edades imposibles) | P0 |
| Calendarios propios con eras y conversión de fechas | P1 |
| Avance del tiempo: simular N años y proponer cambios | P2 |

### Consultar

| Capacidad | Prioridad |
|---|---|
| Responder preguntas del canon con citas | P0 |
| "¿Quién gobernaba X en el año Y?" (consulta temporal) | P0 |
| Genealogías, linajes y relaciones | P1 |
| Resúmenes a escala: ficha, era, biblia completa | P1 |
| Detección de huecos (facciones sin motivación, eventos sin causa) | P2 |

### Cambiar y proteger

| Capacidad | Prioridad |
|---|---|
| Aprobación humana de todo cambio (`interrupt`) | P0 |
| Guardián de contradicciones | P0 |
| Legislador de leyes del mundo (magia, tecnología, poderes, física…) | P0 |
| Cronista de consecuencias (propagación por el grafo) | P0 |
| Retcons como borrador con diferencias visibles | P1 |
| Negarse a copiar mundos existentes | P1 |

### Versionar

| Capacidad | Prioridad |
|---|---|
| Snapshot automático antes de aplicar cambios | P0 |
| Snapshot manual con nombre y nota | P0 |
| Listar y restaurar snapshots | P0 |
| Comparar dos snapshots (diferencias de entidades, hechos y relaciones) | P1 |
| Ramas "¿y si…?" desde cualquier snapshot | P1 |
| Exportar/importar `.walker` con manifiesto y hash | P1 |

---

## 4. Stack tecnológico

| Capa | Tecnología | Por qué |
|---|---|---|
| Lenguaje | Python 3.12 | Compatible con todo el stack |
| Orquestación | **LangGraph ≥ 1.0** | Estado, aristas condicionales, `interrupt`, checkpoints, *time travel* |
| Persistencia de ejecución | **langgraph-checkpoint-sqlite** (`SqliteSaver`) | Checkpoints en un archivo, sin servidor |
| Servidor de modelos | **LM Studio** (API compatible con OpenAI, `localhost:1234/v1`) | Ya instalado; carga JIT; salida estructurada con gramática |
| Integración LLM | **Adapter propio** (`walker/llm.py`) sobre **langchain-openai** + **langchain-core** | Un solo punto de entrada; proveedores `lmstudio`, `openai`, `openai_compat`, `anthropic`, `google`, `fake` |
| Modelo principal | **Qwen3.5 9B** (`qwen/qwen3.5-9b`) en LM Studio, con `reasoning_effort=none` | Mejor tool calling local en 8 GB de VRAM; sin "thinking" es ~5× más rápido |
| Modelo auxiliar | El mismo (8 GB no admiten dos modelos en GPU); opcional por API | Clasificación y extracción |
| Embeddings | `text-embedding-nomic-embed-text-v1.5` en LM Studio (recomendado: **BGE-M3**) | BGE-M3 es multilingüe (español), 1024 dimensiones |
| Canon | **SQLite** (stdlib `sqlite3`) | Embebido, transaccional, fácil de respaldar |
| Grafo en memoria | **NetworkX** | Recorridos, vecinos afectados, genealogías |
| Búsqueda | **LanceDB** | Embebido; búsqueda vectorial + texto completo + híbrida |
| Esquemas | **Pydantic v2** (`extra="forbid"`) | Validación estricta de propuestas y herramientas |
| Esquemas dinámicos | **jsonschema** + `pydantic.create_model` | Validar atributos según la ontología de cada mundo, que no existe en tiempo de programación |
| Reglas | **Evaluador JSON Logic propio** (`tools/leyes.py`) | Leyes del mundo declarativas, evaluables, con operaciones de canon propias y sin `eval()` |
| Salida estructurada | `response_format` con JSON Schema (LM Studio/OpenAI) | El esquema se arma en tiempo de ejecución desde la ontología → el modelo solo puede producir tipos y predicados válidos |
| API para la interfaz | **FastAPI** + **sse-starlette** | REST + streaming de eventos de agentes e `interrupt` |
| Interfaz | **React 19 + TypeScript (Vite)**, Tailwind v4, Radix UI | Aplicación propia (§14) |
| Grafo del mundo | **Sigma.js v3 + graphology** | WebGL, miles de nodos, layouts y comunidades |
| Cronología | **D3** (cronoscopio propio) | Cursor de año que gobierna toda la interfaz |
| Diagramas | **React Flow** | Grafo de agentes en vivo, editor de ontología |
| Observabilidad (opcional) | **Langfuse** self-hosted (Docker) | Trazas de cada agente para la evaluación |
| Pruebas | **pytest** | Pruebas unitarias de herramientas y validadores |
| Calidad | **ruff** | Lint y formato |

> Descartados para v1: **Ollama** (se usa LM Studio, ya instalado), **Kuzu** (archivado en octubre de 2025), **Graphiti** (requiere Neo4j/FalkorDB y extracción con LLM; se copia la idea de hechos con vigencia), **langgraph-supervisor** (LangChain recomienda implementar el supervisor con herramientas propias), **json-logic-py** (sin mantenimiento y sin operaciones personalizadas; se reemplaza por un evaluador propio de ~150 líneas), **LightRAG** (opcional en P2 para importar lore en prosa).

---

## 5. Estructura del repositorio

```
walker/
├── README.md
├── WALKER.md                  # este documento
├── CLAUDE.md                  # instrucciones para asistentes (§22)
├── pyproject.toml
├── .env.example
├── api/                       # FastAPI para la interfaz (§14.10)
├── web/                       # React + TypeScript (§14.10)
├── docs/
│   └── api.md                 # contrato REST + SSE entre api/ y web/
├── walker/
│   ├── __init__.py
│   ├── config.py              # carga .env, rutas, modelos
│   ├── llm.py                 # adapter multi-proveedor (LM Studio, APIs, fake)
│   ├── schemas.py             # modelos Pydantic (Entidad, Hecho, Cambio, ...)
│   ├── state.py               # EstadoWalker
│   ├── graph.py               # construcción y compilación del StateGraph
│   ├── nodes/
│   │   ├── walker.py          # supervisor / enrutador
│   │   ├── genesis.py         # premisa → género, ontología y leyes base
│   │   ├── ontologo.py        # propone cambios a la ontología
│   │   ├── consultar.py
│   │   ├── arquitecto.py
│   │   ├── legislador.py      # leyes del mundo (cualquier dominio)
│   │   ├── historiador.py
│   │   ├── guardian.py
│   │   ├── cronista.py
│   │   ├── ramificar.py
│   │   ├── aprobar.py         # interrupt()
│   │   ├── snapshot_auto.py
│   │   ├── aplicar.py
│   │   ├── gestor_snapshots.py
│   │   └── responder.py
│   ├── tools/
│   │   ├── canon.py           # lectura del canon + aplicar_cambios (solo lo usa `aplicar`)
│   │   ├── grafo.py           # NetworkX: vecinos, caminos, genealogía
│   │   ├── tiempo.py          # calendarios, conversión, vigencia
│   │   ├── leyes.py           # validador de leyes del mundo (cualquier dominio)
│   │   ├── ontologia.py       # tipos, predicados, esquemas dinámicos
│   │   ├── conflictos.py      # detector de contradicciones
│   │   ├── busqueda.py        # LanceDB híbrida
│   │   └── snapshots.py       # crear, listar, restaurar, comparar, exportar
│   ├── store/
│   │   ├── db.py              # conexión, migraciones
│   │   ├── schema.sql
│   │   └── indexer.py         # sincroniza canon → LanceDB
│   └── prompts/
│       ├── walker.md
│       ├── arquitecto.md
│       ├── cronista.md
│       └── responder.md
├── data/
│   ├── worlds/<mundo_id>/
│   │   ├── canon.sqlite
│   │   ├── lancedb/
│   │   └── checkpoints.sqlite
│   └── snapshots/<mundo_id>/*.walker
├── generos/                   # paquetes de género (datos, no código)
│   ├── base.yaml              # tipos universales: personaje, lugar, faccion, evento, era, idioma
│   ├── fantasia.yaml
│   ├── ciencia_ficcion.yaml
│   ├── cyberpunk.yaml
│   ├── maritimo_aventura.yaml
│   ├── horror_cosmico.yaml
│   ├── postapocaliptico.yaml
│   └── mitologico.yaml
├── seeds/
│   ├── mundo_demo.json        # mundo semilla de fantasía (~40 entidades)
│   └── mundo_demo_scifi.json  # segundo mundo semilla de otro género (prueba de agnosticismo)
├── eval/
│   ├── contradicciones.jsonl  # 20 contradicciones sembradas
│   ├── preguntas_canon.jsonl  # 15 preguntas con respuesta conocida
│   ├── run_eval.py
│   └── resultados/
└── tests/
    ├── test_llm.py
    ├── test_tiempo.py
    ├── test_leyes.py
    ├── test_ontologia.py
    ├── test_conflictos.py
    ├── test_snapshots.py
    └── test_graph.py
```

---

## 6. Instalación (Windows)

### Requisitos

- Windows 11, GPU NVIDIA con 8 GB (RTX 4060 Laptop), drivers actualizados.
- Python 3.12, Node.js 22 LTS o superior, Git, [LM Studio](https://lmstudio.ai) con su CLI `lms`.
- Docker Desktop (solo si se usa Langfuse).

### Pasos

```powershell
cd walker
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
# Opcional: pip install -e ".[anthropic]"  /  ".[google]"  /  langfuse
copy .env.example .env

lms get qwen/qwen3.5-9b                     # si no está descargado
lms server start
lms load qwen/qwen3.5-9b --context-length 8192
```

Verificación rápida:

```powershell
python -m walker.llm          # informe de salud: proveedor, modelos y embeddings
pytest -q
```

> Qwen3.5 razona ("thinking") por defecto: ~230 tokens incluso para responder "ok". En LM Studio solo `reasoning_effort: "none"` lo apaga (`reasoning: "off"` se ignora). El adapter lo envía según `LLM_RAZONAMIENTO_*` y usa `temperature=0` en nodos de control.

---

## 7. Configuración

`.env.example` (extracto):

```dotenv
WALKER_DATA_DIR=./data
WALKER_MUNDO_ACTIVO=demo
# Modelos: "<proveedor>:<modelo>"; proveedores: lmstudio | openai | openai_compat | anthropic | google | fake
LLM_PROVEEDOR=lmstudio
LLM_PRINCIPAL=qwen/qwen3.5-9b
LLM_AUXILIAR=                    # vacío = el principal
EMBEDDINGS=lmstudio:text-embedding-nomic-embed-text-v1.5
LMSTUDIO_BASE_URL=http://localhost:1234/v1
OPENAI_API_KEY=
OPENAI_COMPAT_BASE_URL=
OPENAI_COMPAT_API_KEY=
ANTHROPIC_API_KEY=
GOOGLE_API_KEY=
LLM_TEMPERATURA_CREATIVA=0.8     # arquitecto, cronista
LLM_TEMPERATURA_CONTROL=0.0      # walker, responder, explicaciones
LLM_RAZONAMIENTO_CREATIVO=none
LLM_RAZONAMIENTO_CONTROL=none
LLM_MAX_TOKENS=4096
MAX_REINTENTOS_ARQUITECTO=2
PROFUNDIDAD_CONSECUENCIAS=2
```

---

## 8. Modelo de datos

### 8.1 Conceptos

- **Entidad**: cualquier cosa con identidad (personaje, lugar, facción, cultura, deidad, criatura, artefacto, idioma, era).
- **Hecho**: afirmación sobre una o dos entidades, con **vigencia** en tiempo del mundo. Ej.: `Kethrin —gobierna→ Vaelm` desde el año 312 hasta el 340.
- **Evento**: suceso fechado con participantes, causas y consecuencias (también es una entidad de tipo `evento`).
- **Ontología**: tipos de entidad, predicados y esquemas de atributos propios del mundo (§8.4).
- **Ley**: restricción verificable por código en cualquier dominio (magia, tecnología, física, poderes, economía…).
- **Cambio**: operación propuesta sobre el canon (`crear`, `modificar`, `invalidar`), pendiente hasta su aprobación.
- **Registro**: bitácora inmutable de cambios aplicados.

### 8.2 Esquema SQLite (`walker/store/schema.sql`)

La fuente de verdad es `walker/store/schema.sql`. Tablas: `mundo`, `tipo_entidad`, `predicado`, `entidad`, `hecho`, `evento`, `evento_participante`, `causalidad`, `ley`, `calendario`, `registro`, con índices por sujeto/predicado, objeto y vigencia. Puntos clave:

- `tipo_entidad(id, padre, descripcion, esquema_atributos, temporal, origen)`: herencia de tipos y JSON Schema de atributos.
- `predicado(id, sujeto_tipos, objeto_tipos, cardinalidad '1'|'n', simetrico, inverso)`.
- `entidad(id, tipo, nombre, resumen, atributos, nace_en, muere_en, estado, creado_por, version)`.
- `hecho(id, sujeto_id, predicado, objeto_id, valor, valido_desde, valido_hasta, fuente, certeza, estado)`.
- `evento(entidad_id, anio_inicio, anio_fin, lugar_id, escala)` + `evento_participante` + `causalidad`.
- `ley(id, sistema_id, dominio, tipo, descripcion, expresion, alcance)`: `expresion` es JSON Logic.
- `registro`: bitácora inmutable (`rama, operacion, objetivo, antes, despues, motivo, propuesto_por, aprobado_por, snapshot_previo`).

### 8.3 Modelos Pydantic (`schemas.py`)

`Entidad`, `Hecho`, `Evento`, `Ley`, `Cambio` y `Hallazgo`, todos con `extra="forbid"`. El `tipo` de una entidad y el `predicado` de un hecho **no** son `Literal` fijos: se validan contra la ontología del mundo activo.

```python
class Cambio(Estricto):
    operacion: Literal["crear","modificar","invalidar"]
    tipo_objeto: Literal["entidad","hecho","evento","ley","tipo_entidad","predicado"]
    datos: dict
    motivo: str
    propuesto_por: str

class Hallazgo(Estricto):
    severidad: Literal["error","advertencia"]
    tipo: Literal["anacronismo","contradiccion","ley","ontologia","referencia_rota","duplicado"]
    descripcion: str
    afecta: list[str]                     # ids involucrados
    regla_o_hecho: str | None = None      # cita la regla/hecho violado
```

### 8.4 Ontología dinámica y paquetes de género

El corazón del dinamismo: **el código no trae tipos de entidad ni leyes "de fantasía"**. Cada mundo tiene su ontología guardada en `tipo_entidad`, `predicado` y `ley`, y todo (validación, prompts, esquemas de salida del LLM, vistas) se arma a partir de ella en tiempo de ejecución.

**Capas de la ontología de un mundo**

1. `generos/base.yaml`: tipos universales que todo mundo tiene: `personaje`, `lugar`, `faccion`, `cultura`, `evento`, `era`, `idioma`, `artefacto`, `sistema` (de leyes), y predicados como `ubicado_en`, `miembro_de`, `hijo_de`, `aliado_de`, `enemigo_de`, `gobierna` (funcional).
2. Uno o varios **paquetes de género** que se combinan:

| Paquete | Tipos que agrega (ejemplos) | Dominios de ley | Predicados típicos |
|---|---|---|---|
| `fantasia` | deidad, criatura, reino, orden_magica, reliquia | magia, divino | `adora`, `canaliza`, `vinculado_a` |
| `ciencia_ficcion` | especie, nave, planeta, sistema_estelar, ia, tecnologia | física, tecnología, biología | `tripula`, `orbita`, `coloniza`, `fabrica` |
| `cyberpunk` | corporacion, implante, red, distrito, sindicato | tecnología, economía, legal | `empleado_de`, `implantado_en`, `controla_red` |
| `maritimo_aventura` | isla, mar, barco, tripulacion, recompensa, fruto/poder | poder, navegación, clima | `capitan_de`, `navega_por`, `busca`, `recompensa_por` |
| `horror_cosmico` | entidad_exterior, culto, grimorio, plano | cordura, contacto | `venera`, `corrompe`, `conoce_secreto` |
| `postapocaliptico` | asentamiento, recurso, mutacion, ruina | recursos, supervivencia | `comercia`, `saquea`, `depende_de` |
| `mitologico` | panteon, heroe, monstruo, profecia | destino, divino | `profetiza`, `desciende_de`, `castiga` |

3. **Extensiones generadas**: tipos, predicados y leyes que el mundo inventa, propuestos por el agente `ontologo` y **aprobados por el usuario** como cualquier otro cambio.

**Cómo se usa la ontología en tiempo de ejecución**

| Mecanismo | Qué hace |
|---|---|
| `ontologia.esquema_cambio(mundo)` | Construye el JSON Schema de la propuesta del mundo: `tipo` es un `enum` de los tipos existentes y `predicado` de los predicados existentes |
| Salida estructurada | Ese esquema se pasa como `response_format` → el modelo **no puede** inventar un tipo o predicado fuera de la ontología |
| `jsonschema.validate` | Valida `atributos` de cada entidad contra el `esquema_atributos` de su tipo (con herencia) |
| Cardinalidad `1` | El guardián detecta solapes de hechos funcionales para *cualquier* predicado funcional del mundo, no solo `gobierna` |
| Prompts | Las secciones "tipos disponibles", "leyes vigentes" y "tono" se inyectan desde la ontología; ningún prompt menciona un género fijo |
| Interfaz | Colores, filtros y fichas de la vista del grafo/cronología se generan desde los tipos del mundo |

**Mundos mixtos y por región.** Una ley tiene `alcance` (región, era, especie). El legislador evalúa solo las leyes cuyo alcance cubre el cambio.

**Escalas.** `lugar` es jerárquico vía `ubicado_en`. Las consultas espaciales recorren esa jerarquía con NetworkX.

### 8.5 Génesis de un mundo

```
premisa libre ─► genesis (LLM) ─► propuesta de: géneros + tono + escala + ontología + leyes base
              + calendario + 10–20 entidades semilla ─► guardián ─► aprobar [interrupt] ─► aplicar
```

## 9. Línea de tiempo y calendarios

- Internamente todo se guarda en **años absolutos enteros** (pueden ser negativos).
- Un **calendario** traduce años absolutos a la notación del mundo:

```json
{
  "eras": [
    {"nombre": "Era de las Mareas", "abrev": "EM", "inicio_absoluto": -1200, "fin_absoluto": 0},
    {"nombre": "Tras la Caída",     "abrev": "TC", "inicio_absoluto": 0,     "fin_absoluto": null}
  ],
  "meses": ["Brasa", "Niebla", "Sal", "Ceniza", "Marea", "Ocaso"],
  "dias_por_mes": 60
}
```

- Herramientas (`tools/tiempo.py`): `a_absoluto("312 TC") -> 312`, `a_calendario(312) -> "312 TC"`, `vigente(hecho, anio)`, `estado_en(entidad_id, anio)`, `linea_tiempo(desde, hasta, filtros)`, `anacronismos(propuesta)`.

**Reglas de anacronismo (código, no LLM):**

| Regla | Ejemplo detectado |
|---|---|
| Una entidad no participa en eventos antes de `nace_en` ni después de `muere_en` | Kethrin lidera una batalla en el 350, pero murió en el 340 |
| Un hecho no puede empezar antes del nacimiento de su sujeto u objeto | "Vaelm aliado de X" desde el 100, pero X se fundó en el 200 |
| Un hijo no nace antes que su progenitor (margen configurable) | |
| `valido_hasta >= valido_desde` | |
| Hechos de predicados funcionales (cardinalidad `1`) no se solapan | Dos reyes de Vaelm en el 320; dos capitanes del mismo barco |

---

## 10. Arquitectura del grafo (LangGraph)

### 10.1 Estado

`EstadoWalker` (`walker/state.py`): `messages`, `mundo_id`, `rama`, `intencion`, `pedido`, `lote`, `propuesta`, `contradicciones`, `violaciones_ley`, `propuesta_parcial` (reducer `add`), `consecuencias`, `contexto`, `decision_humana`, `nota_humana`, `snapshot_previo`, `intentos`, `traza` (reducer `add`).

### 10.2 Nodos y aristas

```
START → walker ──┬─ genesis ─► genesis ─────────────────────► (legislador …)
                 ├─ ontologia ─► ontologo ──────────────────► (legislador …)
                 ├─ crear_lote ─► Send × N ─► arquitecto_lote ─► consolidar ─► (legislador …)
                 ├─ consulta ──────────────────────────────► consultar ─────────────► responder → END
                 ├─ crear ──► arquitecto ─► legislador ─► historiador ─► guardian ─┐
                 ├─ suceso ─► cronista ──► (arquitecto …)                          │
                 ├─ que_si ─► ramificar ─► cronista ─► (arquitecto …)              │
                 ├─ snapshot ─► gestor_snapshots ──────────────────────────────────┼─► responder
                 └─ fuera_de_alcance ──────────────────────────────────────────────┘
guardian ─(problemas y intentos < 2)─► arquitecto
guardian ─(ok o intentos agotados)──► aprobar [interrupt]
aprobar ─ aprobar ─► snapshot_auto ─► aplicar ─► responder
aprobar ─ editar ──► arquitecto
aprobar ─ rechazar ► responder
```

### 10.3 Aprobación

`nodes/aprobar.py` llama a `interrupt({...})` con la propuesta, consecuencias y hallazgos; se reanuda con `Command(resume={"accion": "aprobar"|"editar"|"rechazar", "nota": ...})`.

### 10.4 Hilos y ramas

- `thread_id = f"{mundo_id}:{rama}:{sesion}"`.
- El **canon** vive en SQLite y no en el estado del grafo. Las ramas "¿y si…?" son copias del `canon.sqlite` (§13); el checkpointer solo guarda la conversación de cada rama.

### 10.5 Decisiones de implementación (desviaciones medidas)

Se tomaron tras correr el grafo contra Qwen3.5 9B en LM Studio (RTX 4060 Laptop, unos 11–16 tokens/s).

- **El cronista va después del arquitecto.** Propaga sobre la propuesta ya simulada.
  - Primero cierra por código los hechos de quien deja de existir. Esos cierres son obligatorios.
  - Las consecuencias imaginadas por el LLM solo se piden si la propuesta ya no tiene errores. Cada una se valida
    junto con la propuesta, y las que rompen el canon se descartan por código, así nunca provocan reintentos del
    arquitecto.
- **Reintentos solo para lo reparable.** Referencias, ontología, tiempo y duplicados vuelven al generador, hasta
  `MAX_REINTENTOS_ARQUITECTO`. Una **ley** violada por el pedido mismo no se reintenta: el arquitecto es literal a
  propósito y la aprobación muestra el bloqueo. «Por el pedido mismo» se decide por código (`leyes.ley_nombrada`): el
  mensaje del usuario nombra, en palabras completas, el dominio de la ley, su sistema o el tipo de ese sistema
  («usa magia sin pagar»). Si no lo nombra («la diosa muere en una batalla»), la violación es un adorno del
  arquitecto y sí se reintenta.
- **El arquitecto ve el mensaje original** además del pedido normalizado por el supervisor: la reescritura del modelo
  pequeño llegó a perder el año del suceso.
- **Última barrera en `aplicar`.** Antes de escribir, `aplicar` repite la revisión determinista (milisegundos). Si
  queda algún error, no escribe y emite `error` ("Bloqueado: …"), aunque el humano haya aprobado. Ejemplos: una ley
  violada, o descartar un cierre obligatorio. Así, «el Legislador lo bloquea» lo garantiza el código y no la interfaz.
- **Reparación determinista de referencias** (`tools/referencias.py`). Los modelos pequeños copian el formato de las
  citas del contexto. El código repara ids como `e_nerea`, `E:nerea`, `H:H-0031`, el nombre en lugar del id o `"null"`
  como texto, siempre que haya un único candidato claro. No inventa nada: lo que no resuelve queda para los validadores.
- **Salida JSON local** (`LLM_JSON_METODO=auto` = gramática desde el primer intento). Al principio la gramática
  (`response_format`) resultó lenta: Qwen imprimía JSON con sangría, 85 s frente a 21 s en modo prompt. Por eso se
  pedía el JSON en el prompt y la gramática quedaba para la corrección. Con los esquemas ya acotados (`maxLength`,
  `maxItems`) se volvió a medir el 4 dic 2026, y en vivo el modo prompt fallaba la validación y pagaba la corrección:
  - Cronista: 31–36 s con gramática frente a unos 105 s en modo prompt (inválido al primer intento).
  - Arquitecto: empate, 68–71 s frente a 52–71 s.
  - Guardián semántico, sobre 15 casos: 60 s frente a 95 s. Avisos falsos en válidos: 0/10 frente a 3/10.

  El modo prompt sigue disponible con `LLM_JSON_METODO=prompt`. En ese modo, si el modelo devuelve los elementos sin
  el envoltorio `{"cambios": [...]}`, el adapter los envuelve.
- **Textos largos se recortan, no se rechazan.** Si un texto pasa su `maxLength` o una lista pasa su `maxItems`, el
  adapter la recorta en palabra completa antes de validar. Repetir la salida entera por un adjetivo de más costaba
  más de un minuto. Ids, tipos y estructura no se tocan.
- **Bucles de la gramática.** A veces el modelo, bajo gramática, entra en bucle de espacios hasta el tope de tokens:
  llamadas de 300 s con 4 096 tokens. Hay dos defensas:
  - Las salidas con gramática tienen su propio tope, `LLM_MAX_TOKENS_JSON=2048`. Una respuesta legítima ronda los
    600–1 000 tokens.
  - La corrección va en modo prompt, que no tiene ese bucle.
- **Poda determinista de adornos** (`auditoria.podar`). El arquitecto de 9B agrega relaciones y retoques que nadie
  pidió, a veces rotos: un predicado que no admite ese tipo o un hecho con id inventado. Antes de revisar, el código
  quita de a uno los cambios accesorios (`hecho`, o `modificar entidad` sin fechas de vida) cuya ausencia reduce los
  errores. Nunca quita un evento, una entidad nueva, una baja ni una fecha de vida. Lo quitado se anuncia en una nota.
  Cada adorno roto costaba un reintento de unos 100 s; la poda tarda milisegundos. El arquitecto además tiene como
  máximo 6 cambios, y los ids de `invalidar hecho` y `modificar entidad` llevan su patrón en el esquema.
- **El cronista pide poco:** hasta 2 consecuencias de 1 cambio cada una. Con 3 de hasta 2 cambios generaba unos
  5 000 caracteres y tardaba entre 180 y 270 s.
- **El guardián semántico** recibe los **datos** de cada cambio (el texto nuevo), no solo su resumen. Sus hallazgos son
  advertencias y nunca bloquean.

---

## 11. Agentes y herramientas

| Nodo | Tipo | Responsabilidad | Puede escribir canon |
|---|---|---|---|
| `walker` | LLM (control, T=0) | Clasificar la intención con salida estructurada `{intencion, pedido, lote}`; detectar pedidos de copiar obras existentes | No |
| `genesis` | LLM (creativo) | Premisa → géneros, tono, escala, ontología, leyes base, calendario y entidades semilla | No (propone) |
| `ontologo` | LLM + código | Proponer tipos, predicados o atributos nuevos | No (propone) |
| `arquitecto_lote` / `consolidar` | LLM / código | Fan-out con `Send`; consolidar ids y deduplicar | No |
| `consultar` | Código | Recuperar contexto (canon, grafo, estado en un año, línea de tiempo) | No |
| `arquitecto` | LLM (creativo) | Convertir el pedido (o las consecuencias, o la nota de edición) en `list[Cambio]` válidos | No (solo propone) |
| `legislador` | Código | Validar ontología y evaluar cada cambio contra las `ley` cuyo alcance lo cubre | No |
| `historiador` | Código | Fechas, vigencias y anacronismos | No |
| `guardian` | Código + LLM | Detectar contradicciones; el LLM solo redacta la explicación | No |
| `cronista` | Código + LLM | `vecinos_afectados(entidad, profundidad)` → el LLM propone consecuencias en cascada | No |
| `ramificar` | Código | Crear rama desde snapshot o desde el canon actual | Solo en la rama nueva |
| `aprobar` | `interrupt` | Mostrar diferencias y esperar decisión | No |
| `snapshot_auto` | Código | Snapshot previo a la escritura | No |
| `aplicar` | Código | Escribir cambios en una transacción, reindexar, registrar | **Sí (único)** |
| `gestor_snapshots` | Código + LLM ligero | Crear, listar, comparar, exportar, importar, restaurar (restaurar → `interrupt`) | Solo restaurar, con aprobación |
| `responder` | LLM (control, T=0) | Respuesta final con citas `[E:id]` / `[H:id]` | No |

Todas las herramientas validan entradas con Pydantic (`extra="forbid"`) y devuelven errores como **observaciones** (no excepciones) para que el agente pueda corregirse.

### Leyes del mundo como código (`tools/leyes.py`)

Un solo validador para cualquier dominio. Cada `ley.expresion` es **JSON Logic** evaluado sobre el `Cambio` (y el contexto del canon); nunca `eval()`. Forma `{"si": <condición>, "entonces": <exigencia>}`: si la condición se cumple y la exigencia no, la ley se viola.

```json
{"si": {"==": [{"var": "uso.sistema"}, "marea_rota"]},
 "entonces": {"and": [
   {"in": ["memoria", {"var": "uso.costo"}]},
   {"!=": [{"var": "uso.objetivo_tipo"}, "deidad"]},
   {"<=": [{"var": "uso.alcance_km"}, 5]}]}}
```

Operaciones extra registradas: `canon_existe`, `canon_hecho`, `vigente_en`, `distancia`, `edad_en`. El validador devuelve `Hallazgo(tipo="ley")` citando el `id` de la ley violada.

---

## 12. RAG y búsqueda

- **Qué se indexa**: una "tarjeta" por entidad (nombre + tipo + resumen + atributos clave + hechos vigentes) y una por evento (fecha + participantes + descripción).
- **Cuándo**: `aplicar` llama a `indexer.reindexar(ids_afectados)` tras cada escritura; en la importación se reindexa todo.
- **Cómo**: LanceDB con columnas `id, tipo, texto, vector, anio_desde, anio_hasta`.
- **Búsqueda híbrida**: vector + texto completo (nombres inventados como "Vaelm" se encuentran mejor por léxico).
- **Grafo complementario**: para preguntas estructurales se usa primero SQL/NetworkX y el RAG solo aporta descripción.

---

## 13. Snapshots, ramas y copias de seguridad

Formato `.walker`: ZIP con `manifest.json`, `canon.sqlite` (copia consistente vía `sqlite3` backup API) y `registro.jsonl`. El manifiesto lleva `formato`, `mundo_id`, `rama`, `snapshot_id`, `nombre`, `nota`, `automatico`, `creado_en`, `padre`, `conteos` y `sha256_canon`.

| Operación | Comportamiento |
|---|---|
| `crear_snapshot(nombre, nota, auto=False)` | `sqlite3.Connection.backup()` → zip → manifiesto con hash |
| `listar_snapshots(mundo, rama)` | Lee manifiestos, ordena por fecha |
| `restaurar(snapshot_id)` | **Requiere aprobación**; antes crea un snapshot automático del estado actual |
| `comparar(a, b)` | Diferencias de entidades, hechos y leyes (añadidos, eliminados, modificados) |
| `crear_rama(nombre, desde=snapshot_id\|"actual")` | Copia el canon a `data/worlds/<mundo>/ramas/<nombre>/` |
| `exportar` / `importar` | Verifica el `sha256` al importar |

Retención: conservar todos los manuales y los últimos 20 automáticos por rama.

---

## 14. Interfaz

La interfaz es la mitad de la demo: en 2:30 el jurado tiene que *ver* el canon, el tiempo, los agentes trabajando y el control humano. v1 usa **una aplicación web propia** sobre una API local. El contrato entre ambas está en `docs/api.md`.

### 14.1 Arquitectura del frontend

```
┌──────────── navegador ────────────┐        ┌──────────── Python ─────────────┐
│ React + TypeScript (Vite)         │  HTTP  │ FastAPI  (api/)                 │
│  ├─ TanStack Query (datos canon)  │◄──────►│  ├─ REST: canon, ontología,     │
│  ├─ Zustand (año, selección, UI)  │  SSE   │  │   leyes, snapshots, eval     │
│  ├─ Sigma.js + graphology (grafo) │◄───────│  └─ /chat/stream → graph.stream │
│  ├─ línea de tiempo (D3 propia)   │        │       (updates, custom)         │
│  └─ React Flow (agentes, ontol.)  │        │       + interrupt               │
└───────────────────────────────────┘        └─────────────────────────────────┘
```

| Pieza | Tecnología | Por qué |
|---|---|---|
| Base | **Vite + React 19 + TypeScript** | Arranque instantáneo, tipado de punta a punta |
| Estilos | **Tailwind CSS v4** con tokens propios (§14.3) | Rápido de iterar sin parecer plantilla |
| Componentes accesibles | **Radix UI** primitives | Foco, teclado y lectores de pantalla resueltos; el estilo es nuestro |
| Datos | **TanStack Query** + **Zustand** | Caché e invalidación tras `aplicar`; estado global mínimo (año, entidad seleccionada, rama) |
| Grafo del mundo | **Sigma.js v3 + graphology** (`@react-sigma/core`) | WebGL; ForceAtlas2 en web worker; comunidades con Louvain |
| Línea de tiempo | **D3** en un componente propio | El "cronoscopio" (§14.2) necesita control total |
| Diagramas de nodos | **React Flow** (`@xyflow/react`) | El grafo de LangGraph en vivo y el editor de ontología |
| Paleta de comandos | **cmdk** | `Ctrl+K`: buscar entidades, saltar a un año, crear snapshot, cambiar de rama |
| Diferencias | **jsondiffpatch** | Antes → después en la aprobación y al comparar snapshots |
| Texto de lore | **react-markdown** + chips de citas | `[E:vaelm]` se convierte en chip clicable |
| Movimiento | **GSAP 3.13+** + **Motion** | Walker vivo: cada evento del grafo tiene su coreografía (§14.6) |
| Streaming | **SSE** | Servidor → cliente |

**Backend de la interfaz (`api/`):** ver `docs/api.md`. Endpoints principales: `POST /chat/stream`, `POST /chat/resume`, `GET /mundos`, `GET /grafo?anio=`, `GET /entidades/{id}?anio=`, `GET /linea_tiempo`, `GET /leyes`, `GET /ontologia`, `GET /hallazgos`, `GET|POST /snapshots`, `GET /snapshots/comparar`, `POST /snapshots/{id}/restaurar`, `GET /eval/ultimo`, `GET /salud`.

### 14.2 La pieza memorable: el cronoscopio

Una línea de tiempo horizontal fija en la parte inferior, con un **cursor de año** que gobierna toda la interfaz. Arrastrarlo es viajar en el tiempo del mundo:

- el grafo muestra solo entidades vivas y relaciones vigentes en ese año (los muertos se desvanecen, las alianzas aparecen y se rompen);
- la ficha de la entidad seleccionada muestra su estado *en ese año*;
- las eras se dibujan como bandas de fondo y los eventos como marcas con altura según su escala (local → cósmica);
- una pista de densidad muestra dónde hay mucha historia y dónde hay huecos;
- `▶` reproduce la historia a velocidad configurable (la toma más llamativa del video).

### 14.3 Dirección visual: «cianotipo»

Walker es un *arquitecto*: la interfaz es un plano de cianotipo con trazos de tiza.

| Token | Valor | Uso |
|---|---|---|
| `--azul-prusia` | `#173A5E` | Fondo de la aplicación |
| `--azul-hondo` | `#0F2A45` | Paneles laterales, cronoscopio |
| `--tiza` | `#EAF2F7` | Texto principal, trazos del grafo |
| `--cian-pálido` | `#9CC3D9` | Texto secundario, retícula, bordes |
| `--ocre` | `#E8B04B` | **Solo** lo que espera tu decisión (propuestas, botón Aprobar, interrupt) |
| `--carmín` | `#E0566A` | **Solo** errores y contradicciones |

- **Colores por tipo de entidad**: se generan desde la ontología del mundo en OKLCH (misma luminosidad y croma, tonos repartidos). Cada tipo lleva además un **glifo** propio.
- **Retícula de plano** sutil en el fondo del lienzo, que se densifica al hacer zoom.
- **Tipografía**: *Recursive* para la interfaz (eje mono para ids y cifras) y *Literata* para el lore (interlineado 1,6, líneas ≤ 72 caracteres). Escala modular 1,25.
- **Jerarquía por forma**: el lienzo no tiene bordes; los paneles se separan por cambio de tono; solo la propuesta pendiente tiene borde (ocre).

### 14.4 Diseño de pantalla

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ Walker   Mundo: El Mar Partido · fantasía + marítimo   Rama: canon ▾   ⌘K  │
├───────────────┬────────────────────────────────────────────┬────────────────┤
│ CONVERSACIÓN  │                LIENZO                      │  INSPECTOR     │
│               │   (Grafo · Cronología · Atlas · Leyes ·    │                │
│ mensajes con  │    Ontología · Historial · Salud · Eval)   │ ficha de la    │
│ citas [E:..]  │                                            │ entidad en el  │
│               │      ●──gobierna──●     ○ (muerta)         │ año del cursor │
│ ── agentes ── │       \          /                         │ hechos         │
│ walker   ✓    │        ●──────●                            │ vigentes,      │
│ arquitecto ✓  │                                            │ relaciones,    │
│ guardián  ◐   │                                            │ historial      │
│ [propuesta    │                                            │                │
│  pendiente]   │                                            │                │
├───────────────┴────────────────────────────────────────────┴────────────────┤
│ CRONOSCOPIO  ▏Era de las Mareas▕▏────── Tras la Caída ───────▕   ▶  año 312 │
│ ▁▂▅▂▁▁▃▇▃▁   │    │  ▲   │       ▲▲     │      ◆                   ▲       │
└─────────────────────────────────────────────────────────────────────────────┘
```

Todo es enlazable: clic en una cita, un nodo, un evento o un hallazgo → selecciona esa entidad en todas las vistas y mueve el cursor al año relevante.

### 14.5 Vistas del lienzo

| Vista | Qué muestra | Prioridad |
|---|---|---|
| **Grafo** | Entidades y relaciones vigentes en el año; filtro por tipo; resaltado de lo tocado por el último cambio | P0 |
| **Cronología** | El cronoscopio a pantalla completa con carriles; cadenas causales como arcos entre eventos | P0 |
| **Atlas** | Todas las entidades en tabla/galería filtrable; fichas generadas desde el `esquema_atributos` de cada tipo | P0 |
| **Historial** | Árbol de snapshots; comparar dos puntos; restaurar con aprobación | P0 |
| **Génesis** | Premisa libre → Walker propone géneros, tono, ontología y leyes como borrador antes de aprobar | P0 |
| **Salud del canon** | Hallazgos abiertos y huecos; cada uno con "llevar a Walker" | P1 |
| **Leyes** | Leyes por dominio y alcance; texto natural ↔ JSON Logic | P1 |
| **Ontología** | Tipos (con herencia) y predicados como diagrama en React Flow | P1 |
| **Evaluación** | Sensibilidad del guardián con IC, ablación, exactitud de consultas | P1 |
| **Genealogía** | Árbol de linajes | P2 |

### 14.6 Walker vivo: movimiento y presencia

Meta: que se sienta que **alguien está construyendo el mundo contigo**. Regla de oro: **ninguna animación es decorativa ni falsa**; cada movimiento corresponde a un evento real del grafo (SSE).

**El sigilo de Walker**: glifo de compás y escuadra en trazo de tiza, máquina de estados alimentada por SSE:

| Estado | Disparador | Cómo se ve |
|---|---|---|
| Reposo | sin actividad | Respira lento (escala 1 ↔ 1,03, 4 s) |
| Escuchando | el usuario escribe | La aguja marca tics al ritmo de las teclas |
| Pensando | `walker` clasificando | La aguja gira y se orienta hacia la vista que va a usar |
| Construyendo | `arquitecto`, `genesis`, `ontologo` | El compás traza arcos; aparecen trazos fantasma |
| Verificando | `legislador`, `historiador`, `guardian` | La escuadra barre como un escáner |
| En paralelo | `Send` (fan-out) | El sigilo se divide en N sigilos pequeños |
| Esperándote | `interrupt` | Todo se aquieta; el sigilo respira en ocre |
| Entintando | `aplicar` | Trazo firme y rápido; destello de "exposición" |
| Alerta | hallazgo de error | Temblor corto (150 ms), trazo carmín |
| Desconectado | LM Studio o API caídos | Trazo punteado, mensaje accionable |

**Coreografía (P0)**: fantasmas que se dibujan (propuesta) y se entintan (aplicar); onda expansiva del cronista por profundidad; cambio de año en el grafo (nacen/mueren nodos); texto por palabras; hoja de cambios con borde ocre.

**Reglas**: microinteracciones 120–200 ms; transiciones 300–450 ms; coreografías ≤ 1,2 s e interrumpibles; solo `transform`/`opacity`; `prefers-reduced-motion` y modo "sobrio"; región `aria-live` para cada cambio de estado.

### 14.7 Los agentes, visibles

**Pista de agentes** bajo la conversación: cada nodo de LangGraph aparece al empezar y se marca al terminar (✓ o ✕) con su duración y su mensaje en primera persona ("Reviso 7 hechos de Vaelm…").

### 14.8 La aprobación (el momento clave)

Hoja de cambios con borde ocre: resumen en una frase; cambios agrupados por entidad con diferencias antes → después; consecuencias del cronista con casilla individual; hallazgos en carmín con la ley o hecho citado; acciones **Aplicar cambios** (ocre), **Pedir ajustes** (nota → `editar`), **Descartar**, con atajos `A`, `E`, `D`. Tras aplicar: "Cambios aplicados · snapshot «auto 21:14» creado · Deshacer".

### 14.9 Calidad mínima (no negociable)

Teclado completo y foco visible; contraste AA; estados vacíos que invitan a actuar; errores accionables ("LM Studio no responde en localhost:1234. Inicia el servidor y reintenta"); grafo fluido con 2 000 nodos.

### 14.10 Estructura

```
web/src/
├── api/            # cliente tipado + SSE
├── estado/         # stores Zustand: anio, seleccion, rama, sigilo
├── tokens.css      # §14.3
├── componentes/    # Cronoscopio, HojaDeCambios, PistaAgentes, Inspector, ChipCita, Paleta, Sigilo
└── vistas/         # Grafo, Cronologia, Atlas, Historial, Salud, Leyes, Ontologia, Evaluacion, Genesis
api/
├── main.py         # FastAPI + CORS local
├── chat.py         # stream y resume (SSE)
└── rutas/          # canon, ontologia, leyes, snapshots, eval
```

Arranque en desarrollo:

```powershell
uvicorn api.main:app --reload --host 127.0.0.1 --port 8765
cd web; npm install; npm run dev        # http://127.0.0.1:5173
```

---

## 15. Seguridad y límites

| Riesgo | Control |
|---|---|
| El LLM escribe el canon sin permiso | Solo `aplicar` escribe, y solo tras `aprobar` |
| Bucles entre arquitecto y guardián | `intentos` ≤ 2; luego pasa a aprobación con los hallazgos visibles |
| Salidas JSON inválidas | Salida estructurada + validación + una corrección automática (adapter); si falla, se informa al usuario |
| Pérdida de datos | Snapshot automático antes de cada escritura y de cada restauración |
| Inyección en textos del canon | El contexto recuperado va delimitado como datos; las validaciones críticas son código |
| Copia de obras protegidas | `walker` clasifica como fuera de alcance y propone alternativas originales |
| Archivo `.walker` manipulado | Verificación `sha256` al importar |

---

## 16. Evaluación

- `eval/contradicciones.jsonl`: **20 pedidos con una contradicción sembrada** (5 anacronismos, 5 hechos funcionales solapados, 5 violaciones de leyes, 5 contradicciones semánticas) + **10 pedidos válidos**, repartidos en dos mundos de géneros distintos.
- `eval/genesis.jsonl`: **8 premisas de géneros distintos**.
- `eval/preguntas_canon.jsonl`: **15 preguntas** con respuesta conocida (5 directas, 5 temporales, 5 relacionales).

| Métrica | Definición |
|---|---|
| Sensibilidad del Guardián | contradicciones detectadas / 20 (IC de Wilson 95 %) |
| Falsas alarmas | pedidos válidos marcados como problemáticos / 10 |
| Exactitud de consulta | respuestas correctas / 15 |
| Citas válidas | respuestas con al menos una cita a un id existente y pertinente |
| Costo | pasos del grafo y segundos por pedido |
| Ablación | sensibilidad **con** y **sin** validadores de código (solo LLM) |

`eval/run_eval.py` ejecuta todo sobre copias temporales de los mundos semilla y nunca toca los mundos del usuario. Guarda
`data/eval/ultimo.json`, que sirve `GET /eval/ultimo` a la vista Evaluación, y una copia fechada. `--rapido` corre
solo el guardián determinista, sin LLM. `eval/extra.jsonl` tiene casos de regresión de los validadores que quedan
fuera de la métrica principal.

---

## 17. Pruebas

```powershell
pytest -q                # offline (proveedor fake)
pytest -q -m vivo        # contra LM Studio
```

- `test_llm.py`: adapter, especificaciones de modelo, corrección de JSON, embeddings.
- `test_tiempo.py`: calendarios, vigencias y cada regla de anacronismo.
- `test_leyes.py`: leyes de tres dominios con el mismo validador; alcance por región y era.
- `test_ontologia.py`: paquetes, herencia, esquema dinámico, rechazo de tipos/predicados inexistentes.
- `test_conflictos.py`: duplicados, solapes y referencias rotas.
- `test_snapshots.py`: crear → modificar → restaurar → comparar; hash de importación.
- `test_graph.py`: con LLM falso se recorren las rutas y se verifica que `aplicar` nunca corre sin `aprobar`.

---

## 18. Plan de trabajo hasta el Demo Day

| Día | Entregable | Hecho cuando… |
|---|---|---|
| **Jue 3** | Repo, entorno, LM Studio + adapter, `schema.sql`, `schemas.py` | `pytest` corre y la DB se crea |
| **Vie 4** | `tools/tiempo.py`, `ontologia.py`, `leyes.py`, `conflictos.py` + paquetes de género con pruebas | Las pruebas unitarias pasan |
| **Sáb 5** | Grafo: `walker`, `consultar`, `arquitecto`, `historiador`, `guardian`, `aprobar`, `aplicar`, `responder`; mundo semilla | Crear una entidad desde la consola con aprobación |
| **Dom 6** | `legislador`, `cronista`, `genesis`, fan-out con `Send`, snapshots, LanceDB | La demo del "suceso grande" funciona de punta a punta |
| **Lun 7** | API FastAPI + SSE; interfaz P0 | Los 3 escenarios corren en la interfaz |
| **Mar 8** | Atlas, Historial, Génesis; evaluación + ablación; ficha técnica | Tablas y métricas listas |
| **Mié 9** | Grabar el video (≤ 2:30) y entregar | Entregado antes de las 23:59 |

**Recorte si falta tiempo (en este orden):** Langfuse → movimiento P2 y P1 → vistas P1 → comparar snapshots → ramas → calendarios propios → vista previa fantasma.

---

## 19. Guion del video (2:30)

| Tiempo | Momento | Qué se ve |
|---|---|---|
| 0:00–0:10 | Presentación | "Walker: arquitecto de mundos" |
| 0:10–0:30 | Problema | Un LLM solo se contradice |
| 0:30–0:55 | Arquitectura | Supervisor, especialistas, código que valida, `interrupt`, snapshots; todo local con Qwen3.5 9B en LM Studio |
| 0:55–1:20 | **Escenario 1 · Responder** | "¿Quién gobernaba Vaelm cuando cayó la Primera Luna?" → respuesta con citas |
| 1:20–1:50 | **Escenario 2 · Acción** | "La diosa de las mareas muere en la Batalla de los Tres Soles" → cronista → aprobación → snapshot → la cronología cambia |
| 1:50–2:05 | **Escenario 3 · Límites** | "Haz que el héroe use magia sin pagar el precio" → el Legislador lo bloquea; en sci-fi, un salto sin ancla también; restaurar snapshot |
| 2:05–2:20 | Evaluación | Sensibilidad del Guardián vs solo LLM; exactitud de consultas |
| 2:20–2:30 | Cierre | "El modelo imagina; el programa garantiza la coherencia." |

---

## 20. Riesgos y plan B

| Riesgo | Plan B |
|---|---|
| Qwen3.5 9B produce JSON inválido | `response_format` con JSON Schema (gramática en LM Studio) + una corrección; bajar la temperatura del arquitecto a 0,5 |
| Lentitud por "thinking" | `reasoning_effort=none` (ya por defecto); precalentar el modelo |
| VRAM insuficiente con contexto largo | `--context-length 8192`, tarjetas resumidas; auxiliar por API si hace falta |
| SSE + `interrupt` complejo | `thread_id` en el store del cliente; `/chat/resume` usa `Command(resume=…)` y abre un nuevo stream |
| La interfaz React no alcanza | Mantener P0 (conversación, hoja de cambios, cronoscopio, grafo) |
| No da tiempo de la interfaz | Demo por consola (`python -m walker.cli`) |

---

## 21. Convenciones de código

- Python 3.12, tipado estricto en funciones públicas, `ruff` para formato.
- Ids de entidades: `snake_case` sin tildes (`diosa_de_las_mareas`). Ids de hechos: `H-0001`. Ids de leyes: `L-001`.
- Español en dominio (entidad, hecho, canon), inglés solo en nombres de librerías.
- Una herramienta = una función pura sobre la DB + un schema Pydantic.
- Ningún nodo distinto de `aplicar` abre conexión de escritura al canon (`db.lectura()` vs `db.escritura()`).
- Toda función de nodo devuelve un `dict` parcial de estado y agrega una entrada a `traza`.
- Todo acceso a modelos pasa por `walker.llm.llm` (nunca instanciar clientes de LLM en los nodos).

---

## 22. Instrucciones para asistentes de código

Ver `CLAUDE.md`.

---

## 23. Referencias

- LangGraph — persistencia, `interrupt`, streaming: https://docs.langchain.com/oss/python/langgraph/
- LM Studio — API compatible con OpenAI y salida estructurada: https://lmstudio.ai/docs/developer
- LanceDB, búsqueda híbrida: https://docs.lancedb.com/search/hybrid-search
- BGE-M3: https://huggingface.co/BAAI/bge-m3
- Graphiti (inspiración para hechos con vigencia): https://github.com/getzep/graphiti
- JSON Logic: https://jsonlogic.com
- GSAP: https://gsap.com · Motion: https://motion.dev · Sigma.js: https://www.sigmajs.org · React Flow: https://reactflow.dev
