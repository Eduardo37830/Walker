# Walker · plan del video del Demo Day (≤ 2:30)

Guion base: WALKER.md §19. Aquí está lo concreto para grabarlo: preparación, frases exactas, qué pulsar, qué decir
y cuánto tarda cada cosa de verdad.

> **Regla de honestidad.** Con Qwen3.5 9B en una RTX 4060 de 8 GB, la grabación real dura de 8 a 9 minutos. El video
> recorta las esperas. Cada recorte lleva un rótulo pequeño, por ejemplo «⏩ 3 min 40 s reales, acelerado». Nada se
> simula: todo lo que se ve en pantalla nace de un evento real del grafo.

## 1. Preparación (una vez, antes de grabar)

1. **Mundos limpios**, con un estado conocido. Esto borra los cambios de prueba:
   ```powershell
   .\.venv\Scripts\python -m walker.cli semilla seeds\mundo_demo.json --reemplazar
   .\.venv\Scripts\python -m walker.cli semilla seeds\mundo_demo_scifi.json --reemplazar
   ```
2. **LM Studio**: carga `qwen/qwen3.5-9b` y el modelo de embeddings. Haz un pedido cualquiera para precalentar: la primera llamada con el modelo frío tarda más.
3. **API** en su puerto propio. El 8000 lo ocupa Docker en esta máquina y le roba conexiones:
   ```powershell
   .\.venv\Scripts\uvicorn api.main:app --host 127.0.0.1 --port 8765
   ```
4. **Interfaz**: `cd web; npm run dev`. Abre `http://127.0.0.1:5173`, no `localhost`.
5. **Ventana** a 1600×900 o más, zoom del navegador al 100 % y movimiento en «pleno» (botón arriba a la derecha).
6. Comprueba la vista **Salud**: «Ninguna contradicción abierta», y que **Evaluación** muestra la última corrida.

## 2. Tiempos reales medidos

Medidos el 4 dic 2026, con todas las optimizaciones.

| Escena | Pedido | Real | Resultado esperado |
|---|---|---|---|
| 1 · Responder | `¿Quién gobernaba Vaelm cuando cayó la Primera Luna?` | ~65 s | Kethrin, con citas `[E:kethrin]` y `[H-0011]`. El cronoscopio salta solo a 330 TC. |
| 2 · Acción | `La diosa de las mareas muere en la Batalla de los Tres Soles.` | ~3:40 + 10 s al aplicar | Evento, muerte de Nerea, hechos cerrados por el Cronista, una consecuencia imaginada y un snapshot automático. |
| 3a · Límites (magia) | `Ilen Varo usa la Marea Rota para hundir un barco sin pagar ningún precio.` | ~2 min | El Legislador marca L-001 en carmín y Aplicar se bloquea. |
| 3b · Límites (sci-fi) | `Inés Okoro hace un salto de pliegue a Vega Fría en el año 2210.` | ~1:30 | L-001 de Kepler: no hay ancla en Vega Fría. |

**Usa estas frases tal cual.** «Haz que el héroe use magia sin pagar el precio», la frase de WALKER.md §19, el
supervisor la entiende como un cambio de *reglas* y no como un suceso. Entonces el bloqueo que se ve no es el del
Legislador. Las frases de arriba nombran a un personaje y la magia, y siempre terminan en el bloqueo de L-001.

## 3. Escenas

| Tiempo | Escena | En pantalla | Voz (sugerida) |
|---|---|---|---|
| 0:00–0:10 | Presentación | Grafo del Mar Partido con el cursor del cronoscopio en movimiento (▶). | «Walker: un arquitecto de mundos ficticios que no se contradice.» |
| 0:10–0:30 | Problema | Texto sobre fondo: un LLM olvida quién murió y rompe sus propias reglas. | «Un LLM solo inventa bien, pero no recuerda ni respeta las reglas de su mundo.» |
| 0:30–0:55 | Arquitectura | Panel **Agentes** durante un pedido. Diagrama: supervisor → especialistas → código que valida → aprobación → snapshot. | «Un equipo de agentes propone; el código verifica fechas, leyes y coherencia; nada entra sin tu aprobación. Todo local, con Qwen3.5 9B en LM Studio.» |
| 0:55–1:20 | **Escena 1** | Escribe la pregunta. El cronoscopio salta a 330 TC, Kethrin revive en el grafo y llega la respuesta con chips de cita. Haz clic en `[H-0011]`. | «Pregunto por una fecha: el mundo entero viaja a ese año y la respuesta cita el canon.» ⏩ |
| 1:20–1:50 | **Escena 2** | Escribe el suceso. Los agentes se encienden y aparece la **hoja de cambios** con la vista previa fantasma en ocre. Muestra los hechos que el Cronista cierra y una consecuencia. Pulsa **Aplicar (A)**: entintado, snapshot automático, la cronología cambia. | «La muerte de una diosa tiene consecuencias. El Cronista las propaga, y yo decido qué entra.» ⏩ |
| 1:50–2:05 | **Escena 3** | 3a: hoja con **L-001 en carmín**; pulsa Aplicar → «Bloqueado: la propuesta viola el canon». Corte a 3b en Kepler (selector **Mundo**): mismo bloqueo. Termina en **Historial → Restaurar** el snapshot automático de la escena 2. | «Las leyes del mundo son código: ni la magia ni la física se saltan. Y todo se puede deshacer.» ⏩ |
| 2:05–2:20 | Evaluación | Vista **Evaluación**: barras de sensibilidad, ablación y consultas. Cifras de `docs/ficha_tecnica.md`. | «20 de 20 errores sembrados detectados y 0 falsas alarmas. El LLM solo acierta 24 de 30; Walker, 30.» |
| 2:20–2:30 | Cierre | Logo y frase. | «El modelo imagina; el programa garantiza la coherencia.» |

## 4. Cómo grabar

- **Graba cada escena por separado** y en orden: 1 → 2 → 3a → 3b → Historial. La escena 3 restaura el snapshot de la 2, así que va después.
- **En cada espera, acelera o corta y pon el rótulo «⏩ N min reales».** Conserva visibles los momentos que cuentan: el panel Agentes cuando un agente termina, la hoja de cambios al abrirse, el entintado al aplicar y el bloqueo.
- **No escribas mientras un turno trabaja.** Cada conversación atiende un turno a la vez.
- **Si un pedido sale raro**, el modelo es estocástico: pulsa **Descartar (D)** y repítelo. En las mediciones, cada escena salió bien al primer intento con estas frases. Aun así, conviene tener una toma de reserva de la escena 2.

## 5. Plan B

| Si… | Entonces |
|---|---|
| La interfaz no carga datos | Comprueba que la API esté en **127.0.0.1:8765**. En el 8000 responde Docker con 404 y sin CORS. |
| LM Studio no responde | Vista **Salud** → el error dice qué falta; carga el modelo y pulsa Reintentar. |
| La escena 2 propone algo absurdo | **Pedir ajustes (E)** con una nota («solo la muerte de Nerea y la batalla») o Descartar y repetir. |
| No hay tiempo para la interfaz | Demo por consola: `.\.venv\Scripts\python -m walker.cli chat demo`, con aprobación «a / e / r». |
| Algo se escribió por error | **Historial → Restaurar** el snapshot automático, o recarga las semillas (paso 1). |
