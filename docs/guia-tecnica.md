# Guía técnica de Walker

Walker es un estudio local para construir mundos ficticios. Cada mundo tiene un canon consultable que reúne entidades, relaciones, acontecimientos, calendarios y leyes. El usuario puede preguntar por ese canon, proponer cambios, explorar una rama alternativa o partir de una premisa nueva con Génesis. El modelo propone y redacta. Los validadores comprueban las reglas implementadas y la persona decide qué cambios se aplican.

## Recorrido por la aplicación

| Vista | Qué permite hacer |
| --- | --- |
| Grafo | Explorar entidades y relaciones por año, filtrar por tipo y seleccionar una entidad para abrir su ficha en el inspector. |
| Cronología | Revisar fechas, eras, escalas de eventos y relaciones causales. El cronoscopio ajusta el año de las vistas que dependen del tiempo. |
| Atlas | Buscar y filtrar fichas del mundo por tipo. |
| Leyes | Consultar las restricciones del mundo, como el precio de la magia o el requisito de un ancla para un salto de pliegue. |
| Ontología | Examinar tipos, atributos y predicados disponibles en el género del mundo. |
| Historial | Guardar snapshots, comparar dos versiones o una versión con la rama actual, y restaurar con confirmación. |
| Salud | Revisar el estado del proveedor y los hallazgos de la auditoría del canon. |
| Evaluación | Consultar las métricas del último informe guardado. |
| Génesis | Describir una premisa y revisar una propuesta de mundo antes de crearla. |

La conversación muestra los pasos de los agentes y convierte las citas en enlaces navegables. `Ctrl + K` abre la búsqueda de entidades, años, vistas y acciones. El selector de mundo permite alternar entre **El Mar Partido** (`demo`, fantasía marítima) y **La Red de Kepler** (`kepler`, ciencia ficción) al cargar las dos [semillas](../seeds).

## Tecnologías y responsabilidades

| Capa | Tecnologías | Uso en Walker |
| --- | --- | --- |
| Motor | Python 3.12, LangGraph, LangChain Core | Estado de conversación, rutas condicionales, procesamiento de lotes e interrupciones para aprobación. |
| Modelos | LM Studio, Qwen3.5 9B, Nomic Embed Text v1.5 | Generación y control del texto por un lado, vectores de búsqueda por el otro. |
| Contratos | Pydantic, pydantic-settings, JSON Schema, PyYAML | Validación de datos, carga de configuración y esquemas derivados de los paquetes de género. |
| Datos | SQLite, NetworkX, LanceDB | Canon y cambios persistentes, representación del mundo como grafo y recuperación vectorial de fichas. |
| API | FastAPI, Uvicorn, SSE con sse-starlette | Rutas REST y flujo de eventos de conversación a través de solicitudes POST. |
| Interfaz | React 19, TypeScript, Vite, TanStack Query, Zustand | Vistas, consultas REST, invalidación tras cambios y estado de sesión y conversación. |
| Visualización | Sigma.js, Graphology, D3, GSAP | Grafo interactivo, cronoscopio y animaciones ligadas al estado de la aplicación. |
| UI y verificación | Tailwind CSS, Radix UI, cmdk, pytest, Ruff, Oxlint | Estilos y componentes interactivos, pruebas y análisis estático. |

Las dependencias del motor están en [pyproject.toml](../pyproject.toml). El frontend declara sus dependencias en [package.json](../web/package.json) y registra las versiones resueltas en [package-lock.json](../web/package-lock.json).

## Qué pasa cuando envías un mensaje

```mermaid
flowchart LR
    U["Conversación o CLI"] --> W["Supervisor"]
    W -->|Consulta| C["Recuperar canon y responder con citas"]
    W -->|Cambio| P["Generar propuesta"]
    P --> V["Comprobar leyes, tiempo y coherencia"]
    V -->|Error reparable| P
    V --> H["Hoja de cambios"]
    H -->|Pedir ajustes| P
    H -->|Descartar| R["Responder"]
    H -->|Aprobar| A["Validación final y snapshot para mundos existentes"]
    A -->|Cambios válidos| S["Escribir en SQLite"]
    A -->|Error| R
```

| Paso | Comportamiento |
| --- | --- |
| Supervisor (`walker`) | Clasifica la intención y deriva el mensaje a consulta, creación, suceso, lote, hipótesis, ontología, Génesis o snapshots. |
| Consulta y respuesta | Recuperan fichas y hechos pertinentes. Cuando se identifica una fecha, la respuesta usa ese contexto temporal. Las citas apuntan a entidades, hechos o leyes. |
| Arquitecto | Transforma el pedido en cambios estructurados mediante un esquema que refleja la ontología activa. En lotes, LangGraph reparte los subpedidos y consolida los cambios. |
| Cronista | Para sucesos e hipótesis, cierra hechos cuya vigencia termina y puede proponer consecuencias adicionales. La hoja permite excluir consecuencias opcionales. |
| Legislador e Historiador | Evalúan leyes ejecutables y comprueban existencia, vigencia y fechas según el calendario del mundo. |
| Guardián | Comprueba conflictos estructurales, como referencias rotas, duplicados y cargos exclusivos que se solapan. La revisión semántica opcional añade avisos con citas verificables. |
| Ontólogo y Génesis | Proponen cambios en tipos, predicados o leyes, o preparan un mundo inicial a partir de una premisa. |
| Aprobación y aplicación | LangGraph guarda la pausa. Al reanudar, Walker aplica la decisión, vuelve a comprobar los cambios aprobados y escribe los que superan la validación final. |

Una hipótesis de tipo «¿y si…?» abre una copia en una rama antes de preparar la propuesta. En la interfaz, la hoja de cambios muestra hallazgos, cambios previstos y consecuencias. Los errores que persisten en la validación final bloquean la escritura. Para restaurar un snapshot, Historial pide confirmación y guarda un respaldo de la rama actual.

El recorrido está implementado en [walker/graph.py](../walker/graph.py) y [walker/nodes/](../walker/nodes/). El [contrato de la API](api.md) describe los eventos SSE, el identificador `thread_id` y los cuerpos para iniciar o reanudar un turno.

## Modelos y configuración

| Ajuste | Valor predeterminado | Función |
| --- | --- | --- |
| `LLM_PROVEEDOR` | `lmstudio` | Define el proveedor cuando el identificador del modelo omite el prefijo. |
| `LLM_PRINCIPAL` | `qwen/qwen3.5-9b` | Atiende los roles creativo y de control. Estos roles usan parámetros distintos para tareas como proponer cambios, clasificar y responder. |
| `LLM_AUXILIAR` | Vacío | El adaptador lo usa para llamadas del rol `auxiliar`. Los nodos actuales del flujo principal llaman a los roles `creativo` y `control`. |
| `EMBEDDINGS` | `lmstudio:text-embedding-nomic-embed-text-v1.5` | Convierte texto de consultas y fichas en vectores para LanceDB. |
| `LMSTUDIO_BASE_URL` | `http://localhost:1234/v1` | URL base del servidor local compatible con OpenAI. |
| `LLM_TEMPERATURA_CREATIVA` / `LLM_TEMPERATURA_CONTROL` | `0.8` / `0.0` | Ajusta la variabilidad por rol. |
| `LLM_RAZONAMIENTO_CREATIVO` / `LLM_RAZONAMIENTO_CONTROL` | `none` / `none` | Ajusta el razonamiento en adaptadores que aceptan esa opción. Un valor vacío omite el parámetro. |
| `LLM_MAX_TOKENS` / `LLM_MAX_TOKENS_JSON` | `4096` / `2048` | Fija el máximo general y el tope adicional para salidas con `response_format`. |
| `LLM_JSON_METODO` | `auto` | En LM Studio y proveedores compatibles configurados como `openai_compat`, intenta primero `response_format` y corrige salidas inválidas mediante un prompt. `prompt` invierte ese orden. |
| `LLM_TIMEOUT_S` | `180` | Límite por llamada al proveedor. Un turno puede invocar el modelo varias veces. |
| `MAX_REINTENTOS_ARQUITECTO` / `PROFUNDIDAD_CONSECUENCIAS` | `2` / `2` | Acota la revisión de propuestas reparables y la propagación de consecuencias. |
| `WALKER_GUARDIAN_SEMANTICO` | `true` | Controla la revisión semántica del Guardián. |
| `WALKER_DATA_DIR` | `data/` | Raíz del canon, los índices, los checkpoints y los resultados. |

Usa el formato `proveedor:modelo` para elegir un proveedor por rol. `lmstudio`, `openai` y `openai_compat` admiten chat y embeddings a través de una API compatible. `anthropic` aporta chat con el extra `.[anthropic]`. `google` admite chat y embeddings con `.[google]`. `fake` permite pruebas sin un servidor de modelos. Las credenciales y URLs se configuran en [`.env.example`](../.env.example). Mantén las claves reales en el entorno o en el archivo local `.env`.

Las salidas estructuradas se validan en el adaptador, con un intento de corrección de formato. Después, los validadores del canon comprueban el significado de los campos dentro del mundo. Al seleccionar un proveedor remoto, se envían a su API el texto del pedido y el contexto pertinente que Walker construye. La configuración predeterminada usa LM Studio en la máquina local. Consulta la [implementación del adaptador](../walker/llm.py) y la [configuración](../walker/config.py).

## Canon, búsqueda y persistencia

- **SQLite.** Cada mundo guarda su canon principal en `data/worlds/<mundo>/canon.sqlite`. Una rama alternativa guarda su propia base en `data/worlds/<mundo>/ramas/<rama>/canon.sqlite`. Las entidades tienen tipos y atributos. Los hechos representan relaciones o valores con vigencia. Los eventos sitúan participantes y acciones en el tiempo.
- **Ontología y leyes.** Los paquetes en [`generos/`](../generos) definen tipos, herencia, predicados y dominios de ley. Walker usa esa información para validar propuestas y generar esquemas específicos del mundo. Las leyes usan un evaluador propio de JSON Logic.
- **Recuperación.** Las consultas combinan coincidencias léxicas e información vectorial de las fichas. Walker fusiona ambos rankings y usa búsqueda léxica si falla el índice o el modelo de embeddings. Al cambiar de modelo de embeddings, ejecuta `python -m walker.cli reindexar demo` y repite para los otros mundos que uses.
- **Checkpoints.** `data/checkpoints.sqlite` guarda el estado del grafo por conversación, incluida la pausa de aprobación. Los snapshots preservan versiones del canon de una rama.
- **Snapshots.** `data/snapshots/<mundo>/` contiene archivos `.walker` con una copia SQLite y un manifiesto con SHA-256. El gestor retiene hasta 20 snapshots automáticos por rama. Los manuales se conservan fuera de ese límite.
- **Resultados.** La evaluación escribe `data/eval/ultimo.json` y una copia fechada. La API sirve el informe más reciente en `GET /eval/ultimo`.

Las estructuras persistentes se describen en el [esquema SQL](../walker/store/schema.sql), el [gestor de snapshots](../walker/tools/snapshots.py) y la [implementación de búsqueda](../walker/tools/busqueda.py). Si especificas `WALKER_DATA_DIR`, estas rutas se resuelven bajo ese directorio.

## Casos de demostración y verificación

1. En **El Mar Partido**, pregunta «¿Quién gobernaba Vaelm cuando cayó la Primera Luna?». La caída se sitúa en 330 TC. El canon identifica a Kethrin y contiene el hecho `H-0011` sobre su gobierno.
2. Envía una propuesta de suceso, revisa la hoja y prueba sus decisiones. Una propuesta válida aprobada modifica el canon y aparece en Historial. Al descartar, la propuesta se cierra y el canon conserva su estado.
3. En **La Red de Kepler**, la ley `L-001` requiere un ancla activa para cada salto de pliegue. El caso `C15` de [contradicciones.jsonl](../eval/contradicciones.jsonl) prueba un salto a Vega Fría sin ancla.

Ejecuta `python -m pytest -q -m "not vivo"` para comprobar el motor y la API con respuestas guionadas. La evaluación rápida usa copias temporales de las semillas y mide la detección estructural. En este conjunto, detecta 15 de 20 contradicciones sembradas y bloquea 0 de 10 cambios válidos. Los cinco casos restantes requieren revisión semántica en la evaluación completa. El video enlazado en el [README](../README.md) identifica en pantalla las escenas grabadas con casos de prueba.

## Operación y diagnóstico

| Síntoma o tarea | Comprobación |
| --- | --- |
| La web no carga los mundos | Abre `http://127.0.0.1:5173` y comprueba que `GET http://127.0.0.1:8765/mundos` responde. `VITE_API_URL` fija la URL de la API. Si cambias el origen del frontend, configura CORS en `api/main.py`. |
| El proveedor no responde | Ejecuta `python -m walker.cli salud` o revisa `GET /salud`. Comprueba el servidor, la URL y los identificadores de chat y embeddings. |
| El chat tarda o falla al generar JSON | Revisa el agente activo y los logs de Uvicorn. El contexto y el tamaño de la propuesta afectan la latencia. Para diagnosticar una salida estructurada en LM Studio puedes probar `LLM_JSON_METODO=prompt`. |
| LanceDB informa una dimensión de vector diferente | Reconstruye el índice del mundo con el modelo de embeddings actual. Si la búsqueda vectorial falla, Walker puede seguir recuperando por texto. |
| Evaluación aparece vacía | Ejecuta `python eval/run_eval.py --rapido` para generar el informe determinista. Ejecuta el comando sin ese indicador para medir también el aporte del modelo, si está disponible. Cada corrida actualiza el informe visible. |
| Quieres explorar la web sin servicios | Inicia Vite con `VITE_MOCK=1`. La interfaz indicará que los datos son simulados. |

El servidor expone la documentación interactiva de FastAPI en `http://127.0.0.1:8765/docs`. La API está planteada para uso local. Las rutas actuales carecen de autenticación de usuarios. Para identificar el alcance de la evaluación y leer las cifras de la corrida registrada, consulta la [ficha técnica](ficha_tecnica.md). La [especificación de diseño](../WALKER.md) documenta las decisiones y el alcance previsto.
