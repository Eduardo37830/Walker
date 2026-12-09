# Contrato API ↔ Web (REST + SSE)

Base: `http://127.0.0.1:8765`. Puerto propio y `127.0.0.1` en lugar de `localhost`: en Windows, Docker suele ocupar el 8000 en todas las interfaces y `localhost` puede resolver a `::1`, así que algunas peticiones acababan en otro servidor. JSON en UTF-8. Años = enteros absolutos del mundo (pueden ser negativos).
`rama` es un query param opcional en todo lo que cuelga de `/mundos/{mundo_id}` (por defecto `canon`).
Este documento es la fuente de verdad: si cambia, cambia aquí primero.

## Tipos (TypeScript)

```ts
type Anio = number;

interface Mundo {
  id: string; nombre: string; premisa: string | null;
  generos: string[]; tono: string | null; escala: string | null;
  conteos: { entidades: number; hechos: number; eventos: number; leyes: number };
}
interface MundoDetalle extends Mundo {
  calendario: Calendario | null;
  ramas: string[];                       // además de "canon"
  rango: { min: Anio; max: Anio } | null; // años con historia (para el cronoscopio)
}
interface Calendario {
  id: string; nombre: string;
  eras: { nombre: string; abrev: string; inicio_absoluto: Anio; fin_absoluto: Anio | null }[];
  meses?: string[]; dias_por_mes?: number;
}

interface TipoEntidad {
  id: string; padre: string | null; descripcion: string;
  esquema_atributos: JSONSchema;          // ya combinado con la herencia
  temporal: boolean; origen: string | null;
  raiz: string;                           // tipo base (personaje, lugar, faccion…)
  n_entidades: number;
}
interface Predicado {
  id: string; sujeto_tipos: string[]; objeto_tipos: string[] | null;
  cardinalidad: "1" | "n"; funcional_en: "sujeto" | "objeto" | "ambos";
  simetrico: boolean; inverso: string | null; descripcion: string | null;
}
interface Ontologia { tipos: TipoEntidad[]; predicados: Predicado[]; dominios_ley: string[] }

interface Entidad {
  id: string; tipo: string; nombre: string; resumen: string;
  atributos: Record<string, unknown>;
  nace_en: Anio | null; muere_en: Anio | null;
  estado: "canon" | "borrador" | "retirado"; version: number;
}
interface Hecho {
  id: string;                            // "H-0001"
  sujeto_id: string; predicado: string; objeto_id: string | null; valor: string | null;
  valido_desde: Anio | null; valido_hasta: Anio | null;
  fuente: string | null; certeza: "canon" | "leyenda" | "disputado";
}
interface Accion {
  actor: string; verbos: string[]; sistema: string | null; costo: string[];
  objetivo: string | null; alcance_km: number | null; destino: string | null;
}
interface Evento {
  id: string; nombre: string; tipo: string; resumen: string;
  anio_inicio: Anio; anio_fin: Anio | null; fecha: string;   // fecha = notación del calendario ("312 TC")
  lugar_id: string | null; escala: "local" | "regional" | "mundial" | "cosmica";
  participantes: { entidad_id: string; rol: string }[];
  causas: string[];                      // ids de eventos causa
}
interface Ley {
  id: string;                            // "L-001"
  sistema_id: string | null; dominio: string;
  tipo: "costo" | "limite" | "prohibicion" | "fuente" | "requisito" | "invariante";
  descripcion: string; expresion: object; alcance: { regiones?: string[]; desde?: Anio; hasta?: Anio; tipos_actor?: string[] } | null;
}
interface Hallazgo {
  severidad: "error" | "advertencia";
  tipo: "anacronismo" | "contradiccion" | "ley" | "ontologia" | "referencia_rota" | "duplicado";
  descripcion: string; afecta: string[]; regla_o_hecho: string | null;
}
interface Hueco { tipo: "sin_motivacion" | "evento_sin_causa" | "vacio_temporal" | "aislada"; descripcion: string; afecta: string[]; desde?: Anio; hasta?: Anio }

interface Cambio {
  operacion: "crear" | "modificar" | "invalidar";
  tipo_objeto: "entidad" | "hecho" | "evento" | "ley" | "tipo_entidad" | "predicado";
  datos: Record<string, unknown>; motivo: string; propuesto_por: string;
}
// Lo que un cambio hace al canon (simulado antes de aprobar). antes=null → creación; despues=null → borrado.
interface Efecto {
  operacion: string; tipo_objeto: string; objetivo: string;
  antes: Record<string, unknown> | null; despues: Record<string, unknown> | null;
  motivo: string; propuesto_por: string;
}
interface Consecuencia {
  indice: number; descripcion: string; cambios: Cambio[];   // el usuario puede aceptar/descartar cada una
  afecta: string[]; profundidad: number;
}
interface Snapshot {
  formato: "walker/1"; mundo_id: string; rama: string; snapshot_id: string;
  nombre: string; nota: string; automatico: boolean; creado_en: string; padre: string | null;
  conteos: { entidades: number; hechos: number; eventos: number; leyes: number };
  sha256_canon: string;
}
```

## REST

| Método y ruta | Respuesta | Notas |
|---|---|---|
| `GET /salud` | `{ ok: boolean, llm: { ok, modelos: {principal, auxiliar, embeddings} }, mundos: number }` | `ok=false` → sigilo "desconectado" con mensaje accionable |
| `GET /paquetes` | `{ id, descripcion, tipos: string[], dominios_ley: string[], sugerencias_genesis: string[] }[]` | Para la pantalla de Génesis |
| `GET /mundos` | `Mundo[]` | |
| `GET /mundos/{m}` | `MundoDetalle` | |
| `GET /mundos/{m}/ontologia` | `Ontologia` | Colores por tipo: se derivan en el cliente (OKLCH) desde `tipos[].id`/`raiz` |
| `GET /mundos/{m}/grafo?anio=` | `{ anio: Anio \| null, nodos: NodoGrafo[], aristas: AristaGrafo[] }` | Sin `anio`: todo. Con `anio`: todos los nodos con `vivo`, aristas con `vigente` |
| `GET /mundos/{m}/entidades?tipo=&q=` | `Entidad[]` | Atlas. `tipo` incluye subtipos; `q` busca en nombre/resumen |
| `GET /mundos/{m}/entidades/{id}?anio=` | `FichaEntidad` | Inspector |
| `GET /mundos/{m}/hechos/{id}?anio=` | `Hecho & { sujeto_nombre, objeto_nombre, vigente }` | Resolver una cita `[H:id]` |
| `GET /mundos/{m}/linea_tiempo?desde=&hasta=&entidad_id=&lugar_id=` | `{ eras, eventos: Evento[], rango, densidad: {anio, n}[] }` | Cronoscopio |
| `GET /mundos/{m}/leyes` | `Ley[]` | |
| `GET /mundos/{m}/hallazgos` | `{ hallazgos: Hallazgo[], huecos: Hueco[] }` | Salud del canon + notas al margen |
| `GET /mundos/{m}/snapshots` | `Snapshot[]` | Más reciente primero |
| `POST /mundos/{m}/snapshots` `{nombre, nota?}` | `Snapshot` | |
| `GET /mundos/{m}/snapshots/comparar?a=&b=` | `{ a, b, entidades: Diff, hechos: Diff, leyes: Diff, conteos }` | `b` puede ser `"actual"` · `Diff = { añadidas: string[], eliminadas: string[], modificadas: {id, antes, despues}[] }` |
| `POST /mundos/{m}/snapshots/{id}/restaurar` `{accion: "aprobar"}` | `{ restaurado: string, respaldo: Snapshot }` | Reemplaza el canon: la UI pide confirmación explícita y solo entonces envía `accion: "aprobar"` (sin ella → 422). `respaldo` permite deshacer |
| `GET /mundos/{m}/ramas` / `POST /mundos/{m}/ramas` `{nombre, desde?}` | `string[]` / `{ rama: string }` | |
| `GET /eval/ultimo` | `ResultadoEval \| null` | Vista Evaluación |

```ts
interface NodoGrafo { id: string; nombre: string; tipo: string; raiz: string; resumen: string;
                      nace_en: Anio | null; muere_en: Anio | null; vivo: boolean; grado: number }
interface AristaGrafo { id: string; fuente: string; destino: string; predicado: string;
                        valido_desde: Anio | null; valido_hasta: Anio | null; vigente: boolean }
interface FichaEntidad {
  entidad: Entidad; tipo: TipoEntidad; anio: Anio | null; fecha: string | null;
  existe: boolean; edad: number | null;
  hechos: (Hecho & { sujeto_nombre: string; objeto_nombre: string | null; vigente: boolean })[];
  eventos: { evento_id: string; nombre: string; anio: Anio; fecha: string; roles: string[] }[];
  historial: { id: number; ts: string; operacion: string; motivo: string | null;
               propuesto_por: string | null; aprobado_por: string | null; snapshot_previo: string | null }[];
}
interface ResultadoEval {
  fecha: string; modelo: string;
  guardian: { detectadas: number; total: number; sensibilidad: number; ic95: [number, number];
              falsas_alarmas: number; validos: number; por_tipo: Record<string, { detectadas: number; total: number }>;
              con_revision_semantica: boolean;        // si se corrió también la revisión semántica (LLM)
              avisos_semanticos_en_validos: number }; // válidos con algún aviso semántico (advierte, no bloquea)
  // null si esa parte no se corrió (eval/run_eval.py --rapido solo corre el guardián)
  // aciertos sobre los 30 casos: Walker completo (código + revisión semántica), solo código, solo LLM
  ablacion: { con_codigo: number; solo_codigo: number; solo_llm: number; total: number } | null;
  consultas: { correctas: number; total: number; citas_validas: number } | null; // citas_validas = respuestas con todas sus citas existentes
  costo: { segundos_promedio: number; pasos_promedio: number } | null;
  genesis?: { limpias: number; total: number; detalle: { id: string; segundos: number; llego_a_aprobacion: boolean; cambios: number; errores: number }[] };
  // valido: el caso es un cambio correcto (sin error sembrado). detecta: Walker lo señala (error del código,
  // el tipo esperado entre los hallazgos o un aviso semántico). bloquea: el código halló un error (aplicar no escribiría).
  // Acierto = valido ? !bloquea : detecta. Un aviso semántico en un válido no es falsa alarma: no bloquea.
  detalle_guardian: { id: string; valido: boolean; tipo_esperado: string | null; detecta: boolean; bloquea: boolean;
                      detecta_codigo: boolean; avisos_semanticos: number; tipos: string[] }[];
}
```

## Chat (SSE)

`POST /chat/stream` con `{ mundo_id: string | null, rama?: string, thread_id?: string, mensaje: string }`.
`mundo_id = null` + una premisa → Génesis de un mundo nuevo.
`POST /chat/resume` con `{ thread_id: string, accion: "aprobar" | "editar" | "rechazar", nota?: string, consecuencias_descartadas?: number[] }`.

Ambos responden `text/event-stream`. Cada mensaje tiene `event:` y `data:` (JSON):

| `event` | `data` | Uso en la interfaz |
|---|---|---|
| `inicio` | `{ thread_id, mundo_id, rama }` | Guardar `thread_id` |
| `nodo_inicio` | `{ nodo, ts }` | Pista de agentes; estado del sigilo (tabla §14.6) |
| `nodo_fin` | `{ nodo, ms, ok }` | ✓ / ✕ con duración |
| `nota` | `{ nodo, texto }` | Mensaje en primera persona del agente ("Reviso 7 hechos de Vaelm…") |
| `intencion` | `{ intencion, pedido }` | El sigilo se orienta a la vista que usará |
| `contexto` | `{ ids: string[], anio: Anio \| null }` | `consultar`: iluminar entidades recuperadas, mover el cursor |
| `propuesta` | `{ cambios: Cambio[], efectos: Efecto[], intento: number }` | Fantasmas en el grafo/cronoscopio |
| `hallazgo` | `Hallazgo` | Temblor carmín en los nodos `afecta` |
| `consecuencias` | `{ origen: string, afectados: { id, profundidad }[], consecuencias: Consecuencia[] }` | Onda expansiva del cronista por profundidad |
| `interrupt` | `{ tipo: "aprobacion_canon" \| "restaurar_snapshot", thread_id, rama, resumen, propuesta: Cambio[], efectos: Efecto[], consecuencias: Consecuencia[], hallazgos: Hallazgo[], pregunta }` | Hoja de cambios (borde ocre); sigilo "esperándote" |
| `aplicado` | `{ snapshot_id, snapshot_nombre, ids_tocados: string[], mundo_id }` | Entintar fantasmas; invalidar queries; aviso con "Deshacer" (= restaurar `snapshot_id`) |
| `token` | `{ texto }` | Texto de la respuesta a medida que llega |
| `respuesta` | `{ texto, citas: { tipo: "E" \| "H" \| "L", id: string }[] }` | Respuesta final; `[E:id]`, `[H:id]`, `[L:id]` → chips |
| `error` | `{ mensaje, nodo? }` | Mensaje accionable |
| `fin` | `{ thread_id, estado: "completo" \| "esperando_aprobacion" }` | Cierra el stream |

Nombres de nodo posibles en `nodo_inicio`/`nodo_fin`: `walker`, `genesis`, `ontologo`, `consultar`, `arquitecto`,
`arquitecto_lote`, `consolidar`, `legislador`, `historiador`, `guardian`, `cronista`, `ramificar`, `aprobar`,
`snapshot_auto`, `aplicar`, `gestor_snapshots`, `responder`.

Tras `aplicado`, el cliente invalida: `grafo`, `entidades`, `linea_tiempo`, `hallazgos`, `snapshots`, `mundos/{m}`.

## Reglas de interpretación

- **Notación de fechas.** `fecha = (anio − era.inicio_absoluto) + " " + era.abrev`, con la era que contiene el año
  (`inicio_absoluto <= anio < fin_absoluto`; `fin_absoluto = null` es abierta). Fuera de toda era: el año absoluto sin
  sufijo. El servidor ya manda `fecha` donde hace falta; el cliente solo la calcula para el cursor del cronoscopio.
- **Intervalos inclusivos.** Una entidad existe en `nace_en <= anio <= muere_en` y un hecho está vigente en
  `valido_desde <= anio <= valido_hasta` (`null` = sin límite por ese lado). Kethrin (muere 340) existe en 340.
- **Grafo.** `nodos` incluye **todas** las entidades, también eventos (`raiz: "evento"`) y eras (`raiz: "era"`); las
  aristas de participación van del participante al evento con `predicado = rol`. Ocultarlos es una decisión del cliente.
  Los eventos son entidades: se citan como `[E:id]`.
- **Densidad.** `linea_tiempo.densidad` va por año exacto (`anio_inicio`); el cliente agrupa según el zoom.
- **Hilos.** El cliente reutiliza `thread_id` en todos los turnos de una conversación (memoria y aprobaciones
  pendientes) y abre uno nuevo al cambiar de mundo o de rama. Un hilo procesa un turno a la vez.
- **Génesis.** `inicio.mundo_id` es `null`; el mundo nuevo llega en `aplicado.mundo_id`. Los datos de mundo (géneros,
  tono, calendario) viajan en `interrupt.mundo_nuevo`, no como `Cambio`. Si la UI ofrece paquetes, los agrega al
  mensaje ("Géneros sugeridos: fantasia, maritimo_aventura").
- **Fallos al aplicar.** Si una propuesta aprobada no se puede aplicar, llega `error` con `nodo: "aplicar"`, no llega
  `aplicado` y el canon no cambia.
