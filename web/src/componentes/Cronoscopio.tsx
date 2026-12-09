// El cronoscopio (§14.2): eras como bandas, eventos como marcas con altura por escala,
// pista de densidad, cursor arrastrable y ▶. El año del cursor vive en Zustand y gobierna todo.
import * as d3 from 'd3'
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { useLineaTiempo, useMundo } from '../api/consultas'
import type { Evento } from '../api/tipos'
import { useEfectos } from '../estado/efectos'
import { useSesion } from '../estado/sesion'
import { eraDe, formatearAnio } from '../lib/calendario'
import { irAEntidad } from '../lib/navegar'
import { useTamano } from '../lib/useTamano'

const ALTURA: Record<string, number> = { local: 0.3, regional: 0.52, mundial: 0.76, cosmica: 1 }
const CARRILES = ['cosmica', 'mundial', 'regional', 'local'] as const
const NOMBRE_ESCALA: Record<string, string> = { cosmica: 'Cósmica', mundial: 'Mundial', regional: 'Regional', local: 'Local' }
const VELOCIDADES = [5, 12, 25, 60]

function Cabeza({ escala, x, y, clase, trazo }: { escala: string; x: number; y: number; clase?: string; trazo?: string }) {
  const r = escala === 'cosmica' ? 5 : escala === 'mundial' ? 4.5 : escala === 'regional' ? 3.8 : 2.6
  if (escala === 'cosmica') return <path className={clase} d={`M${x} ${y - r}l${r} ${r}-${r} ${r}-${r}-${r}z`} strokeDasharray={trazo} />
  if (escala === 'local') return <circle className={clase} cx={x} cy={y} r={r} strokeDasharray={trazo} />
  return <path className={clase} d={`M${x} ${y - r}l${r} ${r * 1.6}h${-2 * r}z`} strokeDasharray={trazo} />
}

/** Reproducción: avanza el año del cursor a `velocidad` años por segundo. */
function useReproduccion(max: number | null, min: number | null) {
  const reproduciendo = useSesion((s) => s.reproduciendo)
  useEffect(() => {
    if (!reproduciendo || max === null || min === null) return
    let acumulado = useSesion.getState().anio ?? min
    if (acumulado >= max) acumulado = min
    let previo = performance.now()
    let id = 0
    const paso = (t: number) => {
      const s = useSesion.getState()
      acumulado += ((t - previo) / 1000) * s.velocidad
      previo = t
      if (acumulado >= max) {
        s.fijarAnio(max)
        s.reproducir(false)
        return
      }
      if (Math.floor(acumulado) !== s.anio) s.fijarAnio(Math.floor(acumulado))
      id = requestAnimationFrame(paso)
    }
    id = requestAnimationFrame(paso)
    return () => cancelAnimationFrame(id)
  }, [reproduciendo, max, min])
}

export function Cronoscopio({ modo = 'barra' }: { modo?: 'barra' | 'completo' }) {
  const { data: lt, isError, refetch } = useLineaTiempo()
  const { data: mundo } = useMundo()
  const anio = useSesion((s) => s.anio)
  const fijarAnio = useSesion((s) => s.fijarAnio)
  const reproduciendo = useSesion((s) => s.reproduciendo)
  const reproducir = useSesion((s) => s.reproducir)
  const velocidad = useSesion((s) => s.velocidad)
  const fijarVelocidad = useSesion((s) => s.fijarVelocidad)
  const entidadId = useSesion((s) => s.entidadId)
  const fantasmas = useEfectos((s) => s.fantasmas)
  const entintados = useEfectos((s) => s.entintados)
  const contenedor = useRef<HTMLDivElement>(null)
  const svg = useRef<SVGSVGElement>(null)
  const zoom = useRef<d3.ZoomBehavior<SVGSVGElement, unknown> | null>(null)
  const { ancho, alto } = useTamano(contenedor)
  const [zt, setZt] = useState(d3.zoomIdentity)
  const [hover, setHover] = useState<{ e: Evento; x: number } | null>(null)
  const arrastrando = useRef(false)
  const encuadre = useRef('')
  const completo = modo === 'completo'

  const cal = mundo?.calendario
  const eras = useMemo(() => lt?.eras ?? cal?.eras ?? [], [lt, cal])
  const rango = lt?.rango ?? mundo?.rango ?? null
  const dominio = useMemo<[number, number]>(() => {
    if (rango) {
      const pad = Math.max(4, (rango.max - rango.min) * 0.035)
      return [rango.min - pad, rango.max + pad]
    }
    if (eras.length) return [eras[0].inicio_absoluto, (eras.at(-1)?.fin_absoluto ?? eras.at(-1)!.inicio_absoluto + 100) as number]
    return [0, 100]
  }, [rango, eras])

  useReproduccion(completo ? null : (rango?.max ?? null), rango?.min ?? null)

  const x = useMemo(() => d3.scaleLinear().domain(dominio).range([0, Math.max(ancho, 1)]), [dominio, ancho])
  const xz = useMemo(() => zt.rescaleX(x), [zt, x])

  // Zoom con la rueda; arrastrar la banda de eras desplaza.
  useEffect(() => {
    const el = svg.current
    if (!el || ancho === 0) return
    const z = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([1, 400])
      .extent([
        [0, 0],
        [ancho, alto],
      ])
      .translateExtent([
        [0, 0],
        [ancho, alto],
      ])
      .filter((e: Event) => e.type === 'wheel' || ((e.type === 'mousedown' || e.type === 'touchstart') && (e.target as Element).classList?.contains('pan')))
      .on('zoom', (e: d3.D3ZoomEvent<SVGSVGElement, unknown>) => setZt(e.transform))
    const sel = d3.select(el)
    sel.call(z).on('dblclick.zoom', null)
    zoom.current = z
    // Vista inicial: si la historia es muy larga, abrir en el tramo reciente (⤢ muestra todo).
    const claveDom = `${dominio[0]}|${dominio[1]}`
    if (encuadre.current !== claveDom && rango) {
      encuadre.current = claveDom
      const span = dominio[1] - dominio[0]
      if (span > 400) {
        const a = rango.max - Math.max(60, span * 0.05)
        const k = span / (dominio[1] - a)
        sel.call(z.transform, d3.zoomIdentity.translate((-(a - dominio[0]) / span) * ancho * k, 0).scale(k))
      } else sel.call(z.transform, d3.zoomIdentity)
    }
    return () => void sel.on('.zoom', null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ancho, alto, dominio])

  // Durante la reproducción, el cursor nunca sale de la vista.
  useEffect(() => {
    if (anio === null || !svg.current || !zoom.current || ancho === 0) return
    const px = xz(anio)
    if (px < 0 || px > ancho) d3.select(svg.current).call(zoom.current.translateTo, x(anio), alto / 2)
  }, [anio, xz, x, ancho, alto])

  const anioDe = (clientX: number) => {
    const r = svg.current!.getBoundingClientRect()
    return Math.round(xz.invert(clientX - r.left))
  }
  const alBajar = (e: PointerEvent<SVGSVGElement>) => {
    if ((e.target as Element).classList.contains('pan') || e.button !== 0) return
    arrastrando.current = true
    e.currentTarget.setPointerCapture(e.pointerId)
    reproducir(false)
    fijarAnio(anioDe(e.clientX))
  }
  const alMover = (e: PointerEvent<SVGSVGElement>) => {
    if (arrastrando.current) fijarAnio(anioDe(e.clientX))
  }
  const alSoltar = () => (arrastrando.current = false)
  const alTeclear = (e: KeyboardEvent) => {
    if (anio === null) return
    const salto: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowUp: 1, ArrowDown: -1, PageUp: 50, PageDown: -50 }
    if (e.key in salto) {
      e.preventDefault()
      fijarAnio(anio + salto[e.key] * (e.shiftKey ? 10 : 1))
    } else if (e.key === 'Home' && rango) {
      e.preventDefault()
      fijarAnio(rango.min)
    } else if (e.key === 'End' && rango) {
      e.preventDefault()
      fijarAnio(rango.max)
    }
  }

  // Geometría
  const H = Math.max(alto, 1)
  const yEra = 15
  const yEje = completo ? H - 26 : H - 36
  const yDens = H
  const altoMarcas = yEje - yEra - 10
  const carrilAlto = altoMarcas / CARRILES.length

  const eventos = useMemo(() => lt?.eventos ?? [], [lt])
  const relacionados = useMemo(() => {
    if (!entidadId) return new Set<string>()
    return new Set(
      eventos.filter((e) => e.id === entidadId || e.lugar_id === entidadId || e.participantes.some((p) => p.entidad_id === entidadId)).map((e) => e.id),
    )
  }, [eventos, entidadId])

  const densidad = useMemo(() => {
    const col = 4
    const cub = new Map<number, number>()
    for (const d of lt?.densidad ?? []) {
      const px = xz(d.anio)
      if (px < -col || px > ancho + col) continue
      const k = Math.floor(px / col)
      cub.set(k, (cub.get(k) ?? 0) + d.n)
    }
    const max = Math.max(1, ...cub.values())
    return [...cub.entries()].map(([k, n]) => ({ x: k * col, h: Math.max(1, (n / max) * 9) }))
  }, [lt, xz, ancho])

  // Los años son enteros: nunca rotular fracciones aunque el zoom sea extremo.
  // Sin rótulos cortados en los bordes (caben ~28 px a cada lado del tick).
  const ticks = xz
    .ticks(Math.max(2, Math.floor(ancho / 110)))
    .filter((t) => Number.isInteger(t) && xz(t) >= 28 && xz(t) <= ancho - 28)
  const era = anio !== null ? eraDe(anio, cal) : null
  const fantasmasEv = [...fantasmas, ...entintados].filter((f) => f.tipo_objeto === 'evento' && f.anio !== null)
  const porId = new Map(eventos.map((e) => [e.id, e]))

  // Modo completo: cada carril (escala) se reparte en filas para que marcas y etiquetas no choquen.
  const filas = useMemo(() => {
    const m = new Map<string, { fila: number; etiqueta: boolean }>()
    if (!completo) return m
    const altoFila = 18
    const maxFilas = Math.max(1, Math.floor((carrilAlto - 14) / altoFila))
    const fin: Record<string, number[]> = {}
    for (const e of [...eventos].sort((a, b) => a.anio_inicio - b.anio_inicio)) {
      const px = xz(e.anio_inicio)
      if (px < -20 || px > ancho + 20) continue
      const ocupadas = (fin[e.escala] ??= [])
      const largo = 14 + e.nombre.length * 6.3
      let f = ocupadas.findIndex((x) => px > x + 6)
      if (f === -1 && ocupadas.length < maxFilas) f = ocupadas.length
      if (f === -1) {
        // No cabe la etiqueta: la marca va en la fila que se libera antes, sin texto.
        f = ocupadas.indexOf(Math.min(...ocupadas))
        m.set(e.id, { fila: f, etiqueta: false })
        ocupadas[f] = Math.max(ocupadas[f], px + 8)
      } else {
        m.set(e.id, { fila: f, etiqueta: true })
        ocupadas[f] = px + largo
      }
    }
    return m
  }, [completo, eventos, xz, ancho, carrilAlto])

  const posY = (e: { id?: string; escala: string }) => {
    if (!completo) return yEje - altoMarcas * (ALTURA[e.escala] ?? 0.3)
    const carril = Math.max(0, CARRILES.indexOf(e.escala as (typeof CARRILES)[number]))
    const fila = (e.id && filas.get(e.id)?.fila) || 0
    return yEra + 8 + carrilAlto * carril + 22 + fila * 18
  }
  const conEtiqueta = (id: string) => filas.get(id)?.etiqueta ?? false

  return (
    <section
      aria-label="Cronoscopio"
      className={`flex h-full min-h-0 select-none ${completo ? 'flex-col bg-prusia' : 'bg-hondo'}`}
    >
      {!completo && (
        <div className="flex w-44 shrink-0 flex-col justify-center gap-1.5 border-r border-linea px-3">
          <span className="rotulo">Cronoscopio</span>
          <div className="flex items-baseline gap-2">
            <output className="mono text-xl leading-none text-tiza" aria-live="off">
              {anio === null ? '—' : formatearAnio(anio, cal)}
            </output>
          </div>
          <span className="truncate text-2xs text-cian">{era?.nombre ?? 'sin calendario'}</span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              className="boton !px-2"
              onClick={() => reproducir(!reproduciendo)}
              disabled={!rango}
              aria-label={reproduciendo ? 'Pausar la historia' : 'Reproducir la historia'}
            >
              {reproduciendo ? '❚❚' : '▶'}
            </button>
            <label className="solo-lector" htmlFor="velocidad">
              Velocidad
            </label>
            <select
              id="velocidad"
              value={velocidad}
              onChange={(e) => fijarVelocidad(Number(e.target.value))}
              className="mono rounded-plano bg-abismo px-1 py-1 text-2xs text-tiza"
            >
              {VELOCIDADES.map((v) => (
                <option key={v} value={v}>
                  {v} a/s
                </option>
              ))}
            </select>
            <button
              type="button"
              className="boton boton-fantasma !px-1.5 text-2xs"
              onClick={() => svg.current && zoom.current && d3.select(svg.current).call(zoom.current.transform, d3.zoomIdentity)}
              title="Ver toda la historia"
            >
              ⤢
            </button>
          </div>
        </div>
      )}
      <div ref={contenedor} className="relative min-h-0 min-w-0 flex-1">
        {isError && (
          <div className="absolute inset-0 z-10 flex items-center justify-center gap-3 text-sm text-tiza">
            No pude cargar la línea de tiempo.
            <button type="button" className="boton" onClick={() => refetch()}>
              Reintentar
            </button>
          </div>
        )}
        {ancho > 0 && (
          <svg
            ref={svg}
            width={ancho}
            height={H}
            className="absolute inset-0 touch-none outline-none"
            role="slider"
            tabIndex={0}
            aria-label="Año del cursor"
            aria-valuemin={rango?.min}
            aria-valuemax={rango?.max}
            aria-valuenow={anio ?? undefined}
            aria-valuetext={anio === null ? 'sin año' : formatearAnio(anio, cal)}
            onPointerDown={alBajar}
            onPointerMove={alMover}
            onPointerUp={alSoltar}
            onPointerCancel={alSoltar}
            onKeyDown={alTeclear}
            style={{ cursor: 'ew-resize' }}
          >
            <defs>
              <clipPath id={`recorte-${modo}`}>
                <rect x={0} y={0} width={ancho} height={H} />
              </clipPath>
            </defs>
            <g clipPath={`url(#recorte-${modo})`}>
              {/* Eras como bandas de fondo; la franja superior sirve para desplazar. */}
              {eras.map((e, i) => {
                const x0 = Math.max(xz(e.inicio_absoluto), -10)
                const x1 = Math.min(xz(e.fin_absoluto ?? dominio[1] + 1e6), ancho + 10)
                if (x1 <= 0 || x0 >= ancho) return null
                return (
                  <g key={e.abrev + i}>
                    <rect x={x0} y={0} width={x1 - x0} height={yEje} fill="var(--cian-palido)" opacity={i % 2 ? 0.07 : 0.035} />
                    <line x1={x0} x2={x0} y1={0} y2={yEje} stroke="var(--linea)" />
                    <text x={Math.max(x0, 0) + 6} y={11} className="mono" fontSize={10} fill="var(--cian-palido)" pointerEvents="none">
                      {e.nombre} · {e.abrev}
                    </text>
                  </g>
                )
              })}
              <rect className="pan" x={0} y={0} width={ancho} height={yEra} fill="transparent" style={{ cursor: 'grab' }}>
                <title>Arrastra para desplazar · rueda para acercar</title>
              </rect>

              {completo &&
                CARRILES.map((c, i) => (
                  <g key={c}>
                    <line x1={0} x2={ancho} y1={yEra + 8 + carrilAlto * (i + 1)} y2={yEra + 8 + carrilAlto * (i + 1)} stroke="var(--reticula)" />
                    <text x={6} y={yEra + 20 + carrilAlto * i} className="rotulo" fontSize={9} fill="var(--cian-palido)" pointerEvents="none">
                      {NOMBRE_ESCALA[c]}
                    </text>
                  </g>
                ))}

              {/* Cadenas causales como arcos (Cronología). */}
              {completo &&
                eventos.flatMap((e) =>
                  e.causas.map((cid) => {
                    const c = porId.get(cid)
                    if (!c) return null
                    const xa = xz(c.anio_inicio)
                    const xb = xz(e.anio_inicio)
                    const ya = posY(c)
                    const yb = posY(e)
                    const alto = Math.min(60, Math.abs(xb - xa) / 3 + 12)
                    return (
                      <path
                        key={`${cid}-${e.id}`}
                        d={`M${xa} ${ya} C${xa} ${ya - alto} ${xb} ${yb - alto} ${xb} ${yb}`}
                        fill="none"
                        stroke="var(--cian-palido)"
                        strokeOpacity={relacionados.has(e.id) || relacionados.has(cid) ? 0.9 : 0.35}
                        strokeDasharray="3 3"
                      />
                    )
                  }),
                )}

              {/* Eventos */}
              {eventos.map((e) => {
                const px = xz(e.anio_inicio)
                if (px < -20 || px > ancho + 20) return null
                const y = posY(e)
                const rel = relacionados.has(e.id)
                const sel = entidadId === e.id
                const color = sel || rel ? 'var(--tiza)' : 'var(--cian-palido)'
                return (
                  <g
                    key={e.id}
                    stroke={color}
                    fill={sel ? 'var(--tiza)' : 'var(--azul-hondo)'}
                    strokeWidth={sel ? 2 : 1.4}
                    style={{ cursor: 'pointer' }}
                    onPointerDown={(ev) => ev.stopPropagation()}
                    onClick={() => irAEntidad(e.id, e.anio_inicio)}
                    onPointerEnter={() => setHover({ e, x: px })}
                    onPointerLeave={() => setHover(null)}
                  >
                    {!completo && <line x1={px} x2={px} y1={yEje} y2={y} strokeOpacity={rel || sel ? 1 : 0.6} />}
                    {e.anio_fin !== null && e.anio_fin > e.anio_inicio && (
                      <line x1={px} x2={xz(e.anio_fin)} y1={y} y2={y} strokeWidth={3} strokeOpacity={0.6} />
                    )}
                    <Cabeza escala={e.escala} x={px} y={y} />
                    {completo && conEtiqueta(e.id) && (
                      <text x={px + 8} y={y + 3.5} fontSize={11} fill={color} stroke="none" pointerEvents="none">
                        {e.nombre}
                      </text>
                    )}
                    <rect x={px - 6} y={y - 8} width={12} height={yEje - y + 8} fill="transparent" stroke="none" />
                  </g>
                )
              })}

              {/* Fantasmas: eventos propuestos (ocre, discontinuos) o recién entintados (tiza). */}
              {fantasmasEv.map((f) => {
                const tinta = entintados.includes(f)
                const px = xz(f.anio!)
                const y = completo ? posY({ escala: f.escala ?? 'regional' }) - 10 : posY({ escala: f.escala ?? 'regional' })
                return (
                  <g
                    key={`f-${f.id}`}
                    className="aparecer"
                    stroke={tinta ? 'var(--tiza)' : 'var(--ocre)'}
                    fill={tinta ? 'var(--tiza)' : 'none'}
                    strokeWidth={1.6}
                    pointerEvents="none"
                  >
                    <line x1={px} x2={px} y1={yEje} y2={y} strokeDasharray={tinta ? undefined : '3 3'} />
                    <Cabeza escala={f.escala ?? 'regional'} x={px} y={y} trazo={tinta ? undefined : '2 2'} />
                    <text x={px + 8} y={y - 4} fontSize={10.5} fill={tinta ? 'var(--tiza)' : 'var(--ocre)'} stroke="none">
                      {f.nombre}
                    </text>
                  </g>
                )
              })}

              {/* Eje */}
              <line x1={0} x2={ancho} y1={yEje} y2={yEje} stroke="var(--cian-palido)" strokeOpacity={0.5} />
              {ticks.map((t) => (
                <g key={t} transform={`translate(${xz(t)},${yEje})`} pointerEvents="none">
                  <line y2={4} stroke="var(--cian-palido)" strokeOpacity={0.6} />
                  <text y={13} textAnchor="middle" className="mono" fontSize={10} fill="var(--cian-palido)">
                    {formatearAnio(t, cal)}
                  </text>
                </g>
              ))}

              {/* Pista de densidad: dónde hay mucha historia y dónde hay huecos. */}
              {!completo && (
                <g fill="var(--cian-palido)" opacity={0.45} pointerEvents="none">
                  {densidad.map((d) => (
                    <rect key={d.x} x={d.x} y={yDens - d.h} width={3} height={d.h} />
                  ))}
                </g>
              )}

              {/* Cursor de año */}
              {anio !== null && (
                <g transform={`translate(${xz(anio)},0)`} pointerEvents="none">
                  <line y1={yEra - 2} y2={yEje + 4} stroke="var(--tiza)" strokeWidth={1.5} />
                  <path d="M-6 3h12v8l-6 5-6-5z" fill="var(--tiza)" transform={`translate(0,${yEra - 16})`} />
                </g>
              )}
            </g>
          </svg>
        )}
        {hover && (
          <div
            className="pointer-events-none absolute z-20 max-w-64 -translate-x-1/2 rounded-plano bg-abismo px-2.5 py-1.5 text-xs text-tiza shadow-lg"
            style={{ left: Math.min(Math.max(hover.x, 120), ancho - 120), bottom: completo ? undefined : H - 8, top: completo ? 8 : undefined }}
          >
            <span className="mono text-cian">{hover.e.fecha || formatearAnio(hover.e.anio_inicio, cal)}</span> · {hover.e.nombre}
            <span className="block text-2xs text-cian">{NOMBRE_ESCALA[hover.e.escala] ?? hover.e.escala}</span>
          </div>
        )}
      </div>
    </section>
  )
}
