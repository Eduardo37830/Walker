# Walker · ficha técnica

**Qué es.** Un estudio local para construir mundos ficticios coherentes. Un equipo de agentes propone, valida y propaga
cambios sobre un canon verificable; el código hace cumplir fechas, leyes del mundo y coherencia; nada entra al canon
sin aprobación humana. Funciona con cualquier género: cada mundo trae su propia ontología y sus propias leyes.

> El modelo imagina; el programa garantiza la coherencia.

## Arquitectura en una línea por pieza

| Pieza | Qué hace |
|---|---|
| **Supervisor** (`walker`) | Clasifica el mensaje: consulta, crear, suceso, «¿y si…?», ontología, génesis, snapshot. |
| **Arquitecto** | El LLM convierte el pedido en cambios estructurados. El JSON Schema se arma en tiempo de ejecución desde la ontología del mundo, así el modelo solo puede usar tipos y predicados que existen. |
| **Cronista** | Propaga consecuencias. Cierra por código los hechos de quien deja de existir; el LLM imagina el resto y el código descarta lo que rompa el canon. |
| **Legislador** | Evalúa las leyes del mundo (JSON Logic propio, sin `eval`): magia, tecnología, biología, física. |
| **Historiador** | Detecta anacronismos con calendarios propios del mundo y hechos con vigencia. |
| **Guardián** | Código: cargos exclusivos solapados, duplicados, referencias rotas, causalidad invertida. LLM: contradicciones de sentido, solo como **avisos con cita verificable**. |
| **Aprobación** | `interrupt` de LangGraph: la persona ve la propuesta, los hallazgos y las consecuencias, y aprueba, edita o rechaza. |
| **Aplicar** | El **único** nodo que escribe en el canon, y solo con aprobación. Antes repite la revisión determinista: si queda un error, no escribe aunque se haya aprobado. Guarda un snapshot automático antes. |

## Stack

- **Orquestación:** LangGraph 1.x, con checkpoints en SQLite.
- **Datos:** canon en SQLite, grafo en memoria con NetworkX, búsqueda híbrida con LanceDB.
- **Modelos:** 100 % local en LM Studio. Qwen3.5 9B (Q4_K_M) con `reasoning_effort=none` y embeddings nomic-embed v1.5. Hay un adapter propio para usar otros proveedores por API.
- **API:** FastAPI con SSE. Cada animación de la interfaz nace de un evento real del grafo.
- **Interfaz:** React 19, TypeScript, Tailwind v4 y Radix. Grafo en Sigma.js (WebGL) y cronoscopio en D3.
- **Hardware de referencia:** portátil con RTX 4060 de 8 GB, unos 11–16 tokens/s.
- **Tamaño:** unas 5 100 líneas de Python en el motor, 440 en la API, 6 900 de TypeScript y 175 pruebas automáticas.

## Resultados medidos

La evaluación corre sobre copias temporales de dos mundos semilla de géneros distintos: fantasía marítima y ciencia
ficción. Se ejecuta con `eval/run_eval.py`, y la última corrida es la del 4 dic 2026.

| Métrica | Resultado |
|---|---|
| **Sensibilidad del guardián** (20 errores sembrados: 5 anacronismos, 5 cargos solapados, 5 leyes violadas, 5 contradicciones de sentido) | **20/20** · IC 95 % de Wilson: 84 %–100 % |
| **Falsas alarmas** (cambios válidos bloqueados) | **0/10** |
| Avisos semánticos en cambios válidos (advierten con cita, no bloquean) | 0/10 |
| **Ablación** (aciertos sobre los 30 casos) | Walker completo **30** · solo código 25 · **solo LLM 24** |
| **Consultas al canon** (15 preguntas: directas, temporales y relacionales) | **15/15** correctas · 13/15 con todas sus citas existentes |
| Costo por consulta | 40 s y 2 pasos del grafo de media |
| Costo de un suceso en vivo (de punta a punta, hasta la aprobación) | 1,5 a 4 min (bloqueo de una ley: 1,5 a 2 min; suceso con consecuencias: unos 3,5 min) |

**Lectura de la ablación.** El LLM solo, con el mismo contexto y las mismas leyes, falla 6 de 30: deja pasar
contradicciones y bloquea cambios válidos. El código solo no ve las contradicciones de sentido, como «Nerea pasa a ser
diosa del fuego». La combinación acierta en los 30 casos: el código bloquea y el LLM avisa.

## Garantías por construcción

- Solo `aplicar` escribe en el canon, y solo con `decision_humana == "aprobar"`. Lo comprueba una prueba que recorre todos los nodos.
- Las validaciones de tiempo, ontología, leyes y conflictos son código determinista con pruebas, nunca una llamada al LLM.
- No hay lógica atada a un género: el género vive en `generos/*.yaml` y en la ontología de cada mundo.
- Los ids que el modelo cita mal (`e_nerea`, `H:H-0031`) se reparan por código si hay un único candidato. Si no, se reportan.
- Snapshots automáticos antes de cada escritura; además hay restauración, comparación, ramas «¿y si…?» y exportación `.walker` con `sha256`.

## Límites conocidos

- **Latencia.** Un modelo de 9B en 8 GB tarda unos 40 s en una consulta y de 1,5 a 4 minutos en un suceso con propagación y revisión. La interfaz muestra el trabajo de cada agente mientras ocurre.
- **La capa semántica es estocástica.** En esta corrida detectó 5/5 contradicciones de sentido sin avisos falsos. En corridas anteriores detectó entre 3 y 5, y llegó a dar avisos falsos en 3 de 10 cambios válidos. Por eso esos avisos nunca bloquean y siempre citan un id del canon que se puede revisar con un clic. Lo estructural (anacronismos, leyes, cargos) es código determinista y no varía.
- **Contexto.** Con 8 192 tokens de contexto, los pedidos muy grandes se recortan. Si la VRAM lo permite, se recomienda 16 k.
- **Fuera de alcance en v1:** imágenes y mapas, narrativa larga, multiusuario y nube.
