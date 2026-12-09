// Tipos del contrato API ↔ Web. Fuente de verdad: docs/api.md (no cambiar aquí sin cambiar allá).

export type Anio = number

/** JSON Schema (subconjunto que usamos para renderizar fichas). */
export interface JSONSchema {
  type?: string | string[]
  title?: string
  description?: string
  properties?: Record<string, JSONSchema>
  items?: JSONSchema
  enum?: unknown[]
  minimum?: number
  maximum?: number
  required?: string[]
  [k: string]: unknown
}

export interface Conteos {
  entidades: number
  hechos: number
  eventos: number
  leyes: number
}

export interface Mundo {
  id: string
  nombre: string
  premisa: string | null
  generos: string[]
  tono: string | null
  escala: string | null
  conteos: Conteos
}

export interface Era {
  nombre: string
  abrev: string
  inicio_absoluto: Anio
  fin_absoluto: Anio | null
}

export interface Calendario {
  id: string
  nombre: string
  eras: Era[]
  meses?: string[]
  dias_por_mes?: number
}

export interface MundoDetalle extends Mundo {
  calendario: Calendario | null
  ramas: string[]
  rango: { min: Anio; max: Anio } | null
}

export interface TipoEntidad {
  id: string
  padre: string | null
  descripcion: string
  esquema_atributos: JSONSchema
  temporal: boolean
  origen: string | null
  raiz: string
  n_entidades: number
}

export interface Predicado {
  id: string
  sujeto_tipos: string[]
  objeto_tipos: string[] | null
  cardinalidad: '1' | 'n'
  funcional_en: 'sujeto' | 'objeto' | 'ambos'
  simetrico: boolean
  inverso: string | null
  descripcion: string | null
}

export interface Ontologia {
  tipos: TipoEntidad[]
  predicados: Predicado[]
  dominios_ley: string[]
}

export interface Entidad {
  id: string
  tipo: string
  nombre: string
  resumen: string
  atributos: Record<string, unknown>
  nace_en: Anio | null
  muere_en: Anio | null
  estado: 'canon' | 'borrador' | 'retirado'
  version: number
}

export type Certeza = 'canon' | 'leyenda' | 'disputado'

export interface Hecho {
  id: string
  sujeto_id: string
  predicado: string
  objeto_id: string | null
  valor: string | null
  valido_desde: Anio | null
  valido_hasta: Anio | null
  fuente: string | null
  certeza: Certeza
}

export interface Accion {
  actor: string
  verbos: string[]
  sistema: string | null
  costo: string[]
  objetivo: string | null
  alcance_km: number | null
  destino: string | null
}

export type Escala = 'local' | 'regional' | 'mundial' | 'cosmica'

export interface Evento {
  id: string
  nombre: string
  tipo: string
  resumen: string
  anio_inicio: Anio
  anio_fin: Anio | null
  fecha: string
  lugar_id: string | null
  escala: Escala
  participantes: { entidad_id: string; rol: string }[]
  causas: string[]
}

export interface Ley {
  id: string
  sistema_id: string | null
  dominio: string
  tipo: 'costo' | 'limite' | 'prohibicion' | 'fuente' | 'requisito' | 'invariante'
  descripcion: string
  expresion: object
  alcance: { regiones?: string[]; desde?: Anio; hasta?: Anio; tipos_actor?: string[] } | null
}

export interface Hallazgo {
  severidad: 'error' | 'advertencia'
  tipo: 'anacronismo' | 'contradiccion' | 'ley' | 'ontologia' | 'referencia_rota' | 'duplicado'
  descripcion: string
  afecta: string[]
  regla_o_hecho: string | null
}

export interface Hueco {
  tipo: 'sin_motivacion' | 'evento_sin_causa' | 'vacio_temporal' | 'aislada'
  descripcion: string
  afecta: string[]
  desde?: Anio
  hasta?: Anio
}

export interface Cambio {
  operacion: 'crear' | 'modificar' | 'invalidar'
  tipo_objeto: 'entidad' | 'hecho' | 'evento' | 'ley' | 'tipo_entidad' | 'predicado'
  datos: Record<string, unknown>
  motivo: string
  propuesto_por: string
}

export interface Efecto {
  operacion: string
  tipo_objeto: string
  objetivo: string
  antes: Record<string, unknown> | null
  despues: Record<string, unknown> | null
  motivo: string
  propuesto_por: string
}

export interface Consecuencia {
  indice: number
  descripcion: string
  cambios: Cambio[]
  afecta: string[]
  profundidad: number
}

export interface Snapshot {
  formato: 'walker/1'
  mundo_id: string
  rama: string
  snapshot_id: string
  nombre: string
  nota: string
  automatico: boolean
  creado_en: string
  padre: string | null
  conteos: Conteos
  sha256_canon: string
}

export interface NodoGrafo {
  id: string
  nombre: string
  tipo: string
  raiz: string
  resumen: string
  nace_en: Anio | null
  muere_en: Anio | null
  vivo: boolean
  grado: number
}

export interface AristaGrafo {
  id: string
  fuente: string
  destino: string
  predicado: string
  valido_desde: Anio | null
  valido_hasta: Anio | null
  vigente: boolean
}

export interface Grafo {
  anio: Anio | null
  nodos: NodoGrafo[]
  aristas: AristaGrafo[]
}

export type HechoFicha = Hecho & { sujeto_nombre: string; objeto_nombre: string | null; vigente: boolean }

export interface FichaEntidad {
  entidad: Entidad
  tipo: TipoEntidad
  anio: Anio | null
  fecha: string | null
  existe: boolean
  edad: number | null
  hechos: HechoFicha[]
  eventos: { evento_id: string; nombre: string; anio: Anio; fecha: string; roles: string[] }[]
  historial: {
    id: number
    ts: string
    operacion: string
    motivo: string | null
    propuesto_por: string | null
    aprobado_por: string | null
    snapshot_previo: string | null
  }[]
}

export interface LineaTiempo {
  eras: Era[]
  eventos: Evento[]
  rango: { min: Anio; max: Anio } | null
  densidad: { anio: Anio; n: number }[]
}

export interface Salud {
  ok: boolean
  llm: { ok: boolean; modelos: { principal: string; auxiliar: string; embeddings: string } }
  mundos: number
}

export interface Paquete {
  id: string
  descripcion: string
  tipos: string[]
  dominios_ley: string[]
  sugerencias_genesis: string[]
}

export interface Diff {
  añadidas: string[]
  eliminadas: string[]
  modificadas: { id: string; antes: unknown; despues: unknown }[]
}

export interface Comparacion {
  a: string
  b: string
  entidades: Diff
  hechos: Diff
  leyes: Diff
  conteos: unknown
}

export interface ResultadoEval {
  fecha: string
  modelo: string
  guardian: {
    detectadas: number
    total: number
    sensibilidad: number
    ic95: [number, number]
    falsas_alarmas: number
    validos: number
    por_tipo: Record<string, { detectadas: number; total: number }>
    /** Si se corrió también la revisión semántica (LLM). */
    con_revision_semantica?: boolean
    /** Válidos con algún aviso semántico: advierte, no bloquea (no es falsa alarma). */
    avisos_semanticos_en_validos?: number
  }
  /** null si esa parte no se corrió (run_eval.py --rapido solo corre el guardián). */
  /** Aciertos sobre los 30 casos: Walker completo (código + revisión semántica), solo código, solo LLM. */
  ablacion: { con_codigo: number; solo_codigo?: number; solo_llm: number; total: number } | null
  /** citas_validas = respuestas con todas sus citas existentes (un conteo, no una fracción). */
  consultas: { correctas: number; total: number; citas_validas: number } | null
  costo: { segundos_promedio: number; pasos_promedio: number } | null
  genesis?: {
    limpias: number
    total: number
    detalle: { id: string; segundos: number; llego_a_aprobacion: boolean; cambios: number; errores: number }[]
  } | null
  /** Acierto = valido ? !bloquea : detecta (ver docs/api.md). */
  detalle_guardian?: {
    id: string
    valido: boolean
    tipo_esperado: string | null
    detecta: boolean
    bloquea: boolean
    detecta_codigo: boolean
    avisos_semanticos: number
    tipos: string[]
  }[]
}

// ───────────── Chat (SSE) ─────────────

export interface PeticionChat {
  mundo_id: string | null
  rama?: string
  thread_id?: string
  mensaje: string
}

export type AccionResume = 'aprobar' | 'editar' | 'rechazar'

export interface PeticionResume {
  thread_id: string
  accion: AccionResume
  nota?: string
  consecuencias_descartadas?: number[]
}

export type NombreNodo =
  | 'walker'
  | 'genesis'
  | 'ontologo'
  | 'consultar'
  | 'arquitecto'
  | 'arquitecto_lote'
  | 'consolidar'
  | 'legislador'
  | 'historiador'
  | 'guardian'
  | 'cronista'
  | 'ramificar'
  | 'aprobar'
  | 'snapshot_auto'
  | 'aplicar'
  | 'gestor_snapshots'
  | 'responder'

export interface Cita {
  tipo: 'E' | 'H' | 'L'
  id: string
}

export interface DatosInterrupt {
  tipo: 'aprobacion_canon' | 'restaurar_snapshot'
  thread_id: string
  rama: string
  resumen: string
  propuesta: Cambio[]
  efectos: Efecto[]
  consecuencias: Consecuencia[]
  hallazgos: Hallazgo[]
  pregunta: string
  /** Génesis: el mundo que se creará (no viaja como Cambio). */
  mundo_nuevo?: MundoNuevo | null
}

export interface MundoNuevo {
  mundo: { id: string; nombre: string; premisa: string | null; generos: string[]; tono: string | null; escala: string | null }
  calendario: { nombre: string; eras: Era[] } | null
}

export interface DatosAplicado {
  /** null en Génesis (no hay snapshot previo). */
  snapshot_id: string | null
  snapshot_nombre: string | null
  ids_tocados: string[]
  mundo_id: string
}

export interface DatosConsecuencias {
  origen: string
  afectados: { id: string; profundidad: number }[]
  consecuencias: Consecuencia[]
}

/** Unión discriminada de los eventos SSE de /chat/stream y /chat/resume. */
export type EventoSSE =
  | { event: 'inicio'; data: { thread_id: string; mundo_id: string | null; rama: string } }
  | { event: 'nodo_inicio'; data: { nodo: NombreNodo | string; ts: string } }
  | { event: 'nodo_fin'; data: { nodo: NombreNodo | string; ms: number; ok: boolean } }
  | { event: 'nota'; data: { nodo: string; texto: string } }
  | { event: 'intencion'; data: { intencion: string; pedido: string } }
  | { event: 'contexto'; data: { ids: string[]; anio: Anio | null } }
  | { event: 'propuesta'; data: { cambios: Cambio[]; efectos: Efecto[]; intento: number } }
  | { event: 'hallazgo'; data: Hallazgo }
  | { event: 'consecuencias'; data: DatosConsecuencias }
  | { event: 'interrupt'; data: DatosInterrupt }
  | { event: 'aplicado'; data: DatosAplicado }
  | { event: 'token'; data: { texto: string } }
  | { event: 'respuesta'; data: { texto: string; citas: Cita[] } }
  | { event: 'error'; data: { mensaje: string; nodo?: string } }
  | { event: 'fin'; data: { thread_id: string; estado: 'completo' | 'esperando_aprobacion' } }
