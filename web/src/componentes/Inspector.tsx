// Inspector: ficha de la entidad seleccionada en el año del cursor (GET /entidades/{id}?anio=).
// Los atributos se renderizan desde el esquema_atributos del tipo (con herencia).
import { useState } from 'react'
import { useFicha, useHallazgos, useMundo } from '../api/consultas'
import type { FichaEntidad, JSONSchema } from '../api/tipos'
import { useSesion } from '../estado/sesion'
import { formatearAnio } from '../lib/calendario'
import { irAEntidad } from '../lib/navegar'
import { humanizar, useTipos } from '../lib/ontologia'
import { useDebounce } from '../lib/useDebounce'
import { ChipCita } from './ChipCita'
import { Glifo } from './Glifo'
import { TarjetaHallazgo } from './HojaDeCambios'

function ValorAtributo({ valor, esquema }: { valor: unknown; esquema?: JSONSchema }) {
  if (valor === null || valor === undefined || valor === '') return <span className="text-tiza-tenue">—</span>
  if (Array.isArray(valor))
    return (
      <span className="flex flex-wrap gap-1">
        {valor.map((v, i) => (
          <span key={i} className="rounded-plano bg-realce px-1.5 py-[1px] text-xs">
            {String(v)}
          </span>
        ))}
      </span>
    )
  if (typeof valor === 'number' || esquema?.type === 'integer' || esquema?.type === 'number') {
    const max = esquema?.maximum
    return (
      <span className="mono">
        {typeof valor === 'number' ? valor.toLocaleString('es') : String(valor)}
        {typeof max === 'number' && <span className="text-cian"> / {max}</span>}
      </span>
    )
  }
  if (typeof valor === 'object') return <code className="mono text-xs">{JSON.stringify(valor)}</code>
  return <span>{String(valor)}</span>
}

function Atributos({ ficha }: { ficha: FichaEntidad }) {
  const props = ficha.tipo.esquema_atributos?.properties ?? {}
  const claves = [...new Set([...Object.keys(props), ...Object.keys(ficha.entidad.atributos)])]
  if (claves.length === 0) return null
  return (
    <section className="mt-4">
      <h3 className="rotulo mb-1.5">Atributos · {ficha.tipo.id}</h3>
      <dl className="grid grid-cols-[minmax(6rem,auto)_1fr] gap-x-3 gap-y-1.5 text-sm">
        {claves.map((k) => (
          <div key={k} className="contents">
            <dt className="text-cian" title={props[k]?.description}>
              {props[k]?.title ?? humanizar(k)}
              {!props[k] && <span className="ml-1 text-2xs text-tiza-tenue">(fuera del esquema)</span>}
            </dt>
            <dd className="min-w-0 text-tiza">
              <ValorAtributo valor={ficha.entidad.atributos[k]} esquema={props[k]} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function Hechos({ ficha }: { ficha: FichaEntidad }) {
  const [todos, setTodos] = useState(false)
  const { data: mundo } = useMundo()
  const cal = mundo?.calendario
  const lista = todos ? ficha.hechos : ficha.hechos.filter((h) => h.vigente)
  const ocultos = ficha.hechos.length - ficha.hechos.filter((h) => h.vigente).length
  return (
    <section className="mt-4">
      <div className="mb-1.5 flex items-baseline justify-between gap-2">
        <h3 className="rotulo">
          Hechos {todos ? '(todos)' : `vigentes en ${ficha.fecha ?? 'el año'}`} · {lista.length}
        </h3>
        {ocultos > 0 && (
          <button type="button" className="shrink-0 whitespace-nowrap text-2xs text-cian underline-offset-2 hover:underline" onClick={() => setTodos(!todos)}>
            {todos ? 'solo vigentes' : `+${ocultos} más`}
          </button>
        )}
      </div>
      {lista.length === 0 ? (
        <p className="text-sm text-tiza-tenue">Ninguno en este año.</p>
      ) : (
        <ul className="flex flex-col gap-1">
          {lista.map((h) => {
            const otro = h.sujeto_id === ficha.entidad.id ? { id: h.objeto_id, nombre: h.objeto_nombre } : { id: h.sujeto_id, nombre: h.sujeto_nombre }
            const directo = h.sujeto_id === ficha.entidad.id
            return (
              <li key={h.id} className={`rounded-plano px-2 py-1 text-sm ${h.vigente ? 'bg-hondo' : 'opacity-60'}`}>
                <div className="flex flex-wrap items-baseline gap-x-1.5">
                  {!directo && otro.id && (
                    <button type="button" className="text-tiza underline decoration-linea underline-offset-2 hover:decoration-tiza" onClick={() => irAEntidad(otro.id!)}>
                      {otro.nombre}
                    </button>
                  )}
                  <span className="mono text-xs text-cian">{h.predicado.replace(/_/g, ' ')}</span>
                  {directo &&
                    (otro.id ? (
                      <button type="button" className="text-tiza underline decoration-linea underline-offset-2 hover:decoration-tiza" onClick={() => irAEntidad(otro.id!)}>
                        {otro.nombre}
                      </button>
                    ) : (
                      <span className="text-tiza">{h.valor}</span>
                    ))}
                </div>
                <div className="mono mt-0.5 flex items-center gap-2 text-2xs text-cian">
                  <span>{h.id}</span>
                  <span>
                    {h.valido_desde === null ? '…' : formatearAnio(h.valido_desde, cal)} – {h.valido_hasta === null ? '…' : formatearAnio(h.valido_hasta, cal)}
                  </span>
                  {h.certeza !== 'canon' && <span className="rounded-plano border border-linea px-1">{h.certeza}</span>}
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

function Estado({ ficha }: { ficha: FichaEntidad }) {
  const { data: mundo } = useMundo()
  const cal = mundo?.calendario
  const e = ficha.entidad
  const anio = ficha.anio
  let texto = ''
  if (anio !== null && !ficha.existe) {
    if (e.nace_en !== null && anio < e.nace_en) texto = `Aún no existe en ${ficha.fecha}: aparece en ${formatearAnio(e.nace_en, cal)}.`
    else if (e.muere_en !== null && anio > e.muere_en) texto = `Ya no existe en ${ficha.fecha}: desapareció en ${formatearAnio(e.muere_en, cal)}.`
  }
  return (
    <div className="mono mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-cian">
      <span>
        {e.nace_en === null ? '…' : formatearAnio(e.nace_en, cal)} – {e.muere_en === null ? '…' : formatearAnio(e.muere_en, cal)}
      </span>
      {ficha.edad !== null && <span>{ficha.edad} años en {ficha.fecha}</span>}
      {e.estado !== 'canon' && <span className="rounded-plano border border-linea px-1">{e.estado}</span>}
      <span>v{e.version}</span>
      {texto && <p className="w-full font-ui text-sm text-tiza">{texto}</p>}
    </div>
  )
}

export function Inspector() {
  const entidadId = useSesion((s) => s.entidadId)
  const anio = useSesion((s) => s.anio)
  const anioQ = useDebounce(anio, 160)
  const { data: ficha, isLoading, isError, refetch } = useFicha(entidadId, anioQ)
  const { data: salud } = useHallazgos()
  const { color, raizDe } = useTipos()
  const seleccionar = useSesion((s) => s.seleccionar)

  if (!entidadId)
    return (
      <section aria-label="Inspector" className="flex h-full flex-col bg-hondo p-4">
        <h2 className="rotulo">Inspector</h2>
        <p className="lore mt-4 text-sm text-cian">
          Selecciona una entidad en el grafo, en el atlas o en una cita de la conversación. Verás cómo era en el año del cursor.
        </p>
      </section>
    )

  const notas = (salud?.hallazgos ?? []).filter((h) => h.afecta.includes(entidadId))
  const huecos = (salud?.huecos ?? []).filter((h) => h.afecta.includes(entidadId))

  return (
    <section aria-label="Inspector" className="flex h-full min-h-0 flex-col bg-hondo">
      <header className="flex items-center justify-between px-4 pb-1 pt-3">
        <h2 className="rotulo">Inspector</h2>
        <button type="button" className="boton boton-fantasma !px-1.5 !py-0.5 text-2xs" onClick={() => seleccionar(null)} aria-label="Quitar selección">
          ✕
        </button>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">
        {isLoading && <p className="mt-3 text-sm text-cian">Cargando ficha…</p>}
        {isError && (
          <div className="mt-3 text-sm text-tiza">
            No pude cargar la ficha de <span className="mono">{entidadId}</span>.{' '}
            <button type="button" className="boton mt-2" onClick={() => refetch()}>
              Reintentar
            </button>
          </div>
        )}
        {ficha && (
          <article className={ficha.existe ? '' : 'opacity-90'}>
            <div className="mt-1 flex items-center gap-2">
              <span
                className="flex size-8 shrink-0 items-center justify-center rounded-full"
                style={ficha.existe ? { background: color(ficha.entidad.tipo) } : { boxShadow: `inset 0 0 0 1.5px ${color(ficha.entidad.tipo)}` }}
              >
                <Glifo raiz={raizDe(ficha.entidad.tipo)} color={ficha.existe ? 'var(--azul-hondo)' : color(ficha.entidad.tipo)} tamano={18} />
              </span>
              <div className="min-w-0">
                <h3 className="truncate text-lg leading-tight text-tiza">{ficha.entidad.nombre}</h3>
                <p className="mono text-2xs" style={{ color: color(ficha.entidad.tipo) }}>
                  {ficha.entidad.tipo}
                  {ficha.tipo.padre && <span className="text-cian"> ← {ficha.tipo.padre}</span>}
                  <span className="text-cian"> · {ficha.entidad.id}</span>
                </p>
              </div>
            </div>
            <Estado ficha={ficha} />
            <p className="lore mt-3 text-[0.95rem] text-tiza">{ficha.entidad.resumen}</p>

            {(notas.length > 0 || huecos.length > 0) && (
              <section className="mt-4" aria-label="Notas al margen">
                <h3 className="rotulo mb-1.5">Notas al margen</h3>
                <ul className="flex flex-col gap-1.5">
                  {notas.map((h, i) => (
                    <TarjetaHallazgo key={i} h={h} />
                  ))}
                  {huecos.map((h, i) => (
                    <li key={`h${i}`} className="rounded-plano border-l-2 border-cian bg-realce/40 px-3 py-1.5 text-sm text-tiza">
                      <span className="mono mr-1.5 text-2xs text-cian">{h.tipo.replace(/_/g, ' ')}</span>
                      {h.descripcion}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <Atributos ficha={ficha} />
            <Hechos ficha={ficha} />

            {ficha.eventos.length > 0 && (
              <section className="mt-4">
                <h3 className="rotulo mb-1.5">Eventos · {ficha.eventos.length}</h3>
                <ul className="flex flex-col gap-0.5">
                  {ficha.eventos.map((ev) => (
                    <li key={ev.evento_id}>
                      <button
                        type="button"
                        onClick={() => irAEntidad(ev.evento_id, ev.anio)}
                        className={`flex w-full items-baseline gap-2 rounded-plano px-2 py-1 text-left text-sm hover:bg-realce ${anio !== null && ev.anio > anio ? 'opacity-60' : ''}`}
                      >
                        <span className="mono w-16 shrink-0 text-xs text-cian">{ev.fecha}</span>
                        <span className="min-w-0 flex-1 text-tiza">{ev.nombre}</span>
                        {ev.roles.length > 0 && <span className="text-2xs text-cian">{ev.roles.join(', ')}</span>}
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {ficha.historial.length > 0 && (
              <section className="mt-4">
                <h3 className="rotulo mb-1.5">Historial</h3>
                <ol className="flex flex-col gap-1 border-l border-linea pl-3">
                  {[...ficha.historial].reverse().map((h) => (
                    <li key={h.id} className="text-xs">
                      <span className="mono text-cian">{new Date(h.ts).toLocaleString('es', { dateStyle: 'short', timeStyle: 'short' })}</span>{' '}
                      <span className="text-tiza">{h.operacion}</span>
                      {h.motivo && <span className="text-tiza-tenue"> · {h.motivo}</span>}
                      <span className="block text-2xs text-cian">
                        {h.propuesto_por && `propuso ${h.propuesto_por}`}
                        {h.aprobado_por && ` · aprobó ${h.aprobado_por}`}
                        {h.snapshot_previo && (
                          <>
                            {' · antes: '}
                            <span className="mono">{h.snapshot_previo}</span>
                          </>
                        )}
                      </span>
                    </li>
                  ))}
                </ol>
              </section>
            )}
            <p className="mt-4 text-2xs text-cian">
              Cita en el chat como <ChipCita cita={{ tipo: 'E', id: ficha.entidad.id }} />
            </p>
          </article>
        )}
      </div>
    </section>
  )
}
