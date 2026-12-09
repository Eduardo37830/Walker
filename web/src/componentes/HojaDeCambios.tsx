// Hoja de cambios (§14.8): el momento clave. Borde ocre porque espera tu decisión.
import * as Checkbox from '@radix-ui/react-checkbox'
import { create as crearDiffer } from 'jsondiffpatch'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Efecto, Hallazgo, MundoNuevo } from '../api/tipos'
import { resolver, useConversacion } from '../estado/conversacion'
import { humanizar, useTipos } from '../lib/ontologia'
import { ChipCita } from './ChipCita'

// Sin diffMatchPatch, jsondiffpatch compara textos enteros (antes → después), que es lo que queremos.
const differ = crearDiffer()

function valor(v: unknown): string {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'string') return v
  if (Array.isArray(v) && v.every((x) => typeof x === 'string')) return v.join(', ')
  if (Array.isArray(v) && v.every((x) => x && typeof x === 'object' && 'entidad_id' in x))
    return v.map((x: { entidad_id: string; rol?: string }) => (x.rol ? `${x.entidad_id} (${x.rol})` : x.entidad_id)).join(', ')
  return JSON.stringify(v)
}

type Linea = { clave: string; tipo: 'nuevo' | 'cambio' | 'quitado'; antes?: unknown; despues?: unknown }

/** Lee el delta de jsondiffpatch en el primer nivel: antes → después por campo. */
export function lineasDiff(antes: Record<string, unknown> | null, despues: Record<string, unknown> | null): Linea[] {
  if (!antes && despues) return Object.entries(despues).map(([clave, v]) => ({ clave, tipo: 'nuevo', despues: v }))
  if (antes && !despues) return Object.entries(antes).map(([clave, v]) => ({ clave, tipo: 'quitado', antes: v }))
  const delta = differ.diff(antes ?? {}, despues ?? {}) as Record<string, unknown> | undefined
  if (!delta) return []
  return Object.entries(delta).map(([clave, d]) => {
    if (Array.isArray(d) && d.length === 1) return { clave, tipo: 'nuevo', despues: d[0] }
    if (Array.isArray(d) && d.length === 3 && d[1] === 0 && d[2] === 0) return { clave, tipo: 'quitado', antes: d[0] }
    if (Array.isArray(d) && d.length === 2) return { clave, tipo: 'cambio', antes: d[0], despues: d[1] }
    // Cambio anidado: mostramos el objeto completo antes → después.
    return { clave, tipo: 'cambio', antes: antes?.[clave], despues: despues?.[clave] }
  })
}

export function TablaDiff({ antes, despues }: { antes: Record<string, unknown> | null; despues: Record<string, unknown> | null }) {
  const lineas = lineasDiff(antes, despues)
  if (lineas.length === 0) return <p className="text-xs text-cian">Sin diferencias.</p>
  return (
    <dl className="grid grid-cols-[minmax(5rem,auto)_1fr] gap-x-3 gap-y-1 text-xs">
      {lineas.map((l) => (
        <div key={l.clave} className="contents">
          <dt className="mono pt-0.5 text-cian">{l.clave}</dt>
          <dd className="min-w-0 break-words">
            {l.tipo === 'nuevo' && <span className="text-tiza">{valor(l.despues)}</span>}
            {l.tipo === 'quitado' && <span className="text-tiza-tenue line-through">{valor(l.antes)}</span>}
            {l.tipo === 'cambio' && (
              <span>
                <span className="text-tiza-tenue line-through decoration-cian">{valor(l.antes)}</span>
                <span className="mx-1.5 text-cian" aria-label="pasa a">
                  →
                </span>
                <span className="text-tiza">{valor(l.despues)}</span>
              </span>
            )}
          </dd>
        </div>
      ))}
    </dl>
  )
}

const VERBO: Record<string, string> = { crear: 'Crear', modificar: 'Modificar', invalidar: 'Invalidar' }

function GrupoEfectos({ objetivo, efectos }: { objetivo: string; efectos: Efecto[] }) {
  const { color, raizDe } = useTipos()
  const tipoObj = efectos[0].tipo_objeto
  const tipoEntidad = (efectos[0].despues?.tipo ?? efectos[0].antes?.tipo) as string | undefined
  return (
    <li className="rounded-plano bg-hondo p-3">
      <div className="mb-2 flex flex-wrap items-baseline gap-2">
        <span className="rotulo">{efectos.map((e) => VERBO[e.operacion] ?? e.operacion).join(' · ')} {tipoObj}</span>
        {tipoObj === 'entidad' || tipoObj === 'evento' ? (
          <ChipCita cita={{ tipo: 'E', id: objetivo }} />
        ) : (
          <span className="mono text-xs text-tiza">{objetivo}</span>
        )}
        {tipoEntidad && <span className="mono text-2xs" style={{ color: color(tipoEntidad) }}>{raizDe(tipoEntidad)}</span>}
      </div>
      {efectos.map((e, i) => (
        <div key={i} className={i ? 'mt-2 border-t border-linea pt-2' : ''}>
          <TablaDiff antes={e.antes} despues={e.despues} />
          <p className="mt-1.5 text-2xs text-cian">
            {e.motivo} · <span className="mono">{e.propuesto_por}</span>
          </p>
        </div>
      ))}
    </li>
  )
}

export function TarjetaHallazgo({ h }: { h: Hallazgo }) {
  const ref = h.regla_o_hecho
  return (
    <li className="rounded-plano border-l-2 border-carmin bg-carmin-velo px-3 py-2 text-sm">
      <p className="flex items-center gap-2 text-2xs uppercase tracking-wider">
        <span className="font-semibold text-carmin-claro">{h.severidad === 'error' ? 'Error' : 'Advertencia'}</span>
        <span className="mono text-cian">{h.tipo}</span>
      </p>
      <p className="mt-1 text-tiza">{h.descripcion}</p>
      {(ref || h.afecta.length > 0) && (
        <p className="mt-1.5 flex flex-wrap items-center gap-1 text-2xs text-cian">
          {ref && (
            <>
              <span>según</span>
              <ChipCita cita={{ tipo: ref.startsWith('L-') ? 'L' : 'H', id: ref }} />
            </>
          )}
          {h.afecta.length > 0 && <span className="ml-1">afecta</span>}
          {h.afecta.map((id) => (
            <ChipCita key={id} cita={{ tipo: 'E', id }} />
          ))}
        </p>
      )}
    </li>
  )
}

/** Una hoja nueva por interrupt: la clave reinicia casillas, nota y modo de ajuste. */
export function HojaDeCambios() {
  const it = useConversacion((s) => s.interrupt)
  // Se monta mientras haya interrupt (aunque esté plegada) para no perder las casillas.
  if (!it) return null
  return <Hoja key={`${it.thread_id}|${it.resumen}|${it.efectos.length}`} />
}

/** Génesis: los datos del mundo que se creará (interrupt.mundo_nuevo). */
function MundoNuevoFicha({ mn }: { mn: MundoNuevo }) {
  const { mundo, calendario } = mn
  return (
    <section aria-label="Mundo nuevo" className="mb-4 rounded-plano bg-hondo p-3">
      <h3 className="rotulo mb-1">Mundo nuevo</h3>
      <p className="lore text-lg text-tiza">{mundo.nombre}</p>
      {mundo.premisa && <p className="lore mt-1 text-sm italic text-tiza-tenue">{mundo.premisa}</p>}
      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        <dt className="text-cian">Géneros</dt>
        <dd className="text-tiza">{mundo.generos.length ? mundo.generos.map(humanizar).join(' · ') : '—'}</dd>
        {mundo.tono && (
          <>
            <dt className="text-cian">Tono</dt>
            <dd className="text-tiza">{mundo.tono}</dd>
          </>
        )}
        {mundo.escala && (
          <>
            <dt className="text-cian">Escala</dt>
            <dd className="text-tiza">{mundo.escala}</dd>
          </>
        )}
        {calendario && (
          <>
            <dt className="text-cian">Calendario</dt>
            <dd className="text-tiza">
              {calendario.nombre}
              {calendario.eras.length > 0 && (
                <span className="mono text-cian"> · {calendario.eras.map((e) => `${e.nombre} (${e.abrev})`).join(', ')}</span>
              )}
            </dd>
          </>
        )}
      </dl>
    </section>
  )
}

function Hoja() {
  const it = useConversacion((s) => s.interrupt)
  const abierta = useConversacion((s) => s.hojaAbierta)
  const abrir = useConversacion((s) => s.abrirHoja)
  const [descartadas, setDescartadas] = useState<number[]>([])
  const [ajustando, setAjustando] = useState(false)
  const [nota, setNota] = useState('')
  const titulo = useRef<HTMLHeadingElement>(null)
  const campoNota = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (it && abierta) titulo.current?.focus()
  }, [it, abierta])

  useEffect(() => {
    if (ajustando) campoNota.current?.focus()
  }, [ajustando])

  // Atajos A / E / D (fuera de campos de texto). Escape pliega la hoja.
  useEffect(() => {
    if (!it || !abierta) return
    const alTeclear = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (t.closest('input, textarea, [contenteditable], [role="dialog"]') || e.metaKey || e.ctrlKey || e.altKey) return
      const k = e.key.toLowerCase()
      if (k === 'a') {
        e.preventDefault()
        resolver('aprobar', undefined, descartadas)
      } else if (k === 'e') {
        e.preventDefault()
        setAjustando(true)
      } else if (k === 'd') {
        e.preventDefault()
        resolver('rechazar')
      } else if (e.key === 'Escape') abrir(false)
    }
    window.addEventListener('keydown', alTeclear)
    return () => window.removeEventListener('keydown', alTeclear)
  }, [it, abierta, descartadas, abrir])

  const grupos = useMemo(() => {
    const g = new Map<string, Efecto[]>()
    for (const e of it?.efectos ?? []) g.set(e.objetivo, [...(g.get(e.objetivo) ?? []), e])
    return [...g.entries()]
  }, [it])

  if (!it || !abierta) return null
  const consecuencias = [...it.consecuencias].sort((a, b) => a.profundidad - b.profundidad)
  const aceptadas = consecuencias.length - descartadas.length

  return (
    <section
      aria-labelledby="hoja-titulo"
      className="aparecer absolute bottom-3 right-3 top-12 z-30 flex w-[min(36rem,calc(100%-1.5rem))] flex-col rounded-plano border-2 border-ocre bg-abismo shadow-2xl"
    >
      <header className="flex items-start justify-between gap-3 border-b border-linea px-4 py-3">
        <div>
          <p className="rotulo !text-ocre">{it.tipo === 'restaurar_snapshot' ? 'Restaurar snapshot' : 'Hoja de cambios'} · rama {it.rama}</p>
          <h2 id="hoja-titulo" ref={titulo} tabIndex={-1} className="mt-1 text-lg leading-snug text-tiza">
            {it.resumen}
          </h2>
        </div>
        <button type="button" className="boton boton-fantasma !px-2" onClick={() => abrir(false)} aria-label="Plegar la hoja (Escape)">
          ✕
        </button>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
        {it.mundo_nuevo && <MundoNuevoFicha mn={it.mundo_nuevo} />}
        {it.hallazgos.length > 0 && (
          <section aria-label="Hallazgos" className="mb-4">
            <h3 className="rotulo mb-2">Hallazgos ({it.hallazgos.length})</h3>
            <ul className="flex flex-col gap-2">
              {it.hallazgos.map((h, i) => (
                <TarjetaHallazgo key={i} h={h} />
              ))}
            </ul>
          </section>
        )}

        <section aria-label="Cambios propuestos" className="mb-4">
          <h3 className="rotulo mb-2">Cambios ({it.efectos.length})</h3>
          {grupos.length === 0 ? (
            <p className="text-sm text-cian">La propuesta no trae efectos simulados.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {grupos.map(([obj, efs]) => (
                <GrupoEfectos key={obj} objetivo={obj} efectos={efs} />
              ))}
            </ul>
          )}
        </section>

        {consecuencias.length > 0 && (
          <section aria-label="Consecuencias del cronista">
            <h3 className="rotulo mb-2">
              Consecuencias del cronista · {aceptadas} de {consecuencias.length} incluidas
            </h3>
            <ul className="flex flex-col gap-1.5">
              {consecuencias.map((c) => {
                const incluida = !descartadas.includes(c.indice)
                const id = `cons-${c.indice}`
                return (
                  <li key={c.indice} className={`flex gap-3 rounded-plano p-2 ${incluida ? 'bg-hondo' : 'bg-transparent opacity-70'}`} style={{ marginLeft: `${(c.profundidad - 1) * 0.9}rem` }}>
                    <Checkbox.Root
                      id={id}
                      checked={incluida}
                      onCheckedChange={(v) =>
                        setDescartadas((d) => (v === true ? d.filter((x) => x !== c.indice) : [...d, c.indice]))
                      }
                      className="mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-[3px] border border-cian bg-transparent data-[state=checked]:border-tiza data-[state=checked]:bg-tiza"
                    >
                      <Checkbox.Indicator className="text-hondo">
                        <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden>
                          <path d="M1.5 5.2 4 7.5 8.5 2.5" fill="none" stroke="currentColor" strokeWidth="1.8" />
                        </svg>
                      </Checkbox.Indicator>
                    </Checkbox.Root>
                    <label htmlFor={id} className="min-w-0 cursor-pointer text-sm">
                      <span className={incluida ? 'text-tiza' : 'text-tiza-tenue line-through'}>{c.descripcion}</span>
                      <span className="mt-1 flex flex-wrap items-center gap-1 text-2xs text-cian">
                        <span className="mono">prof. {c.profundidad}</span>
                        <span>· {c.cambios.length} cambio{c.cambios.length === 1 ? '' : 's'}</span>
                      </span>
                    </label>
                  </li>
                )
              })}
            </ul>
          </section>
        )}
      </div>

      <footer className="border-t border-linea px-4 py-3">
        {ajustando && (
          <div className="mb-3">
            <label htmlFor="nota-ajuste" className="rotulo mb-1 block">
              ¿Qué ajusto?
            </label>
            <textarea
              id="nota-ajuste"
              ref={campoNota}
              rows={2}
              value={nota}
              onChange={(e) => setNota(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && nota.trim()) {
                  e.preventDefault()
                  resolver('editar', nota)
                }
                if (e.key === 'Escape') setAjustando(false)
              }}
              placeholder="Por ejemplo: que la batalla sea en el 338"
              className="campo resize-none"
            />
          </div>
        )}
        <p className="mb-2 text-sm text-tiza">{it.pregunta}</p>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="boton boton-decision" onClick={() => resolver('aprobar', undefined, descartadas)}>
            Aplicar cambios <kbd className="tecla">A</kbd>
          </button>
          {ajustando ? (
            <button type="button" className="boton" disabled={!nota.trim()} onClick={() => resolver('editar', nota)}>
              Enviar ajustes <kbd className="tecla">Enter</kbd>
            </button>
          ) : (
            <button type="button" className="boton" onClick={() => setAjustando(true)}>
              Pedir ajustes <kbd className="tecla">E</kbd>
            </button>
          )}
          <button type="button" className="boton boton-fantasma" onClick={() => resolver('rechazar')}>
            Descartar <kbd className="tecla">D</kbd>
          </button>
        </div>
      </footer>
    </section>
  )
}
