// Capa SVG sobre el grafo: fantasmas de la propuesta (ocre, discontinuos), entintado al aplicar,
// onda del cronista por profundidad, temblor carmín de los hallazgos y pulso del contexto.
// Las posiciones se actualizan en cada render de sigma; solo se anima transform/opacity.
import { useGSAP } from '@gsap/react'
import type Graph from 'graphology'
import gsap from 'gsap'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import type Sigma from 'sigma'
import { useEfectos, type Coreografia, type Fantasma } from '../estado/efectos'
import { useSesion } from '../estado/sesion'

gsap.registerPlugin(useGSAP)

type Punto = { x: number; y: number; r: number }

function Coreo({ c, sobrio }: { c: Coreografia; sobrio: boolean }) {
  const ref = useRef<SVGGElement>(null)
  const terminar = useEfectos((s) => s.terminar)
  const items = useMemo(() => {
    if (c.tipo === 'onda') return [{ id: c.origen, prof: 0 }, ...c.afectados.map((a) => ({ id: a.id, prof: a.profundidad }))]
    return c.ids.map((id) => ({ id, prof: 0 }))
  }, [c])

  useGSAP(
    () => {
      const q = gsap.utils.selector(ref)
      const fin = () => terminar(c.clave)
      if (sobrio) {
        // Sin movimiento: marcas estáticas un instante.
        gsap.set(q('.anillo'), { opacity: 0.9 })
        gsap.delayedCall(1.2, fin)
        return
      }
      if (c.tipo === 'onda') {
        const tl = gsap.timeline({ onComplete: fin })
        items.forEach((it, i) => {
          tl.fromTo(q(`[data-i="${i}"] .anillo`), { scale: 0.4, opacity: 0.95 }, { scale: 2.4, opacity: 0, duration: 0.7, ease: 'power2.out' }, Math.min(it.prof * 0.2, 0.6))
        })
      } else if (c.tipo === 'temblor') {
        const tl = gsap.timeline({ onComplete: fin })
        tl.fromTo(q('.anillo'), { opacity: 0, scale: 0.8 }, { opacity: 1, scale: 1, duration: 0.12 })
          .fromTo(q('.sacude'), { x: -3 }, { x: 3, duration: 0.0375, repeat: 3, yoyo: true, ease: 'none' })
          .to(q('.sacude'), { x: 0, duration: 0.02 })
          .to(q('.anillo'), { opacity: 0, duration: 0.4 }, '+=0.7')
      } else if (c.tipo === 'contexto') {
        gsap.fromTo(q('.anillo'), { scale: 2, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.45, ease: 'power3.out', stagger: 0.08 })
        gsap.to(q('.anillo'), { opacity: 0, duration: 0.5, delay: 1.1, onComplete: fin })
      } else if (c.tipo === 'entintar') {
        const tl = gsap.timeline({ onComplete: fin })
        tl.fromTo(q('.anillo'), { scale: 1.6, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.3, ease: 'power3.out', stagger: 0.03 }).to(q('.anillo'), {
          opacity: 0,
          duration: 0.5,
          delay: 0.3,
        })
      }
    },
    { scope: ref, dependencies: [c.clave, sobrio] },
  )

  const trazo = c.tipo === 'temblor' ? 'var(--carmin)' : 'var(--tiza)'
  return (
    <g ref={ref}>
      {items.map((it, i) => (
        <g key={`${it.id}-${i}`} data-nodo={it.id} data-i={i}>
          <g className="sacude">
            <circle
              className="anillo"
              data-radio="1.9"
              r={12}
              fill="none"
              stroke={trazo}
              strokeWidth={c.tipo === 'onda' ? 1.6 : 2}
              opacity={0}
              style={{ transformBox: 'fill-box', transformOrigin: 'center' }}
            />
          </g>
        </g>
      ))}
    </g>
  )
}

function FantasmaNodo({ f, tinta, sobrio, indice }: { f: Fantasma; tinta: boolean; sobrio: boolean; indice: number }) {
  const ref = useRef<SVGGElement>(null)
  useGSAP(
    () => {
      if (sobrio) return
      const q = gsap.utils.selector(ref)
      if (tinta) gsap.fromTo(q('.cuerpo'), { opacity: 1, scale: 1.25 }, { scale: 1, opacity: 0, duration: 1.1, ease: 'power2.in' })
      else gsap.fromTo(q('.cuerpo'), { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.42, ease: 'back.out(1.6)', delay: indice * 0.12 })
    },
    { scope: ref, dependencies: [tinta, sobrio] },
  )
  const color = tinta ? 'var(--tiza)' : 'var(--ocre)'
  const esModif = f.operacion !== 'crear'
  return (
    <g ref={ref} data-fantasma={f.id} data-modif={esModif ? '1' : undefined}>
      <g className="cuerpo" style={{ transformBox: 'fill-box', transformOrigin: 'center' }}>
        <circle
          className="anillo-f"
          data-radio={esModif ? '1.5' : undefined}
          r={esModif ? 14 : 11}
          fill={tinta ? 'var(--tiza)' : 'none'}
          fillOpacity={tinta ? 0.25 : 0}
          stroke={color}
          strokeWidth={2}
          strokeDasharray={tinta ? undefined : '4 3'}
        />
        {!esModif && (
          <text y={-17} textAnchor="middle" fontSize={11.5} fill={color} fontWeight={600} style={{ paintOrder: 'stroke', stroke: 'var(--azul-prusia)', strokeWidth: 3 }}>
            {f.nombre}
          </text>
        )}
      </g>
    </g>
  )
}

export function CapaEfectos({ sigma, graph }: { sigma: Sigma; graph: Graph }) {
  const fantasmas = useEfectos((s) => s.fantasmas)
  const entintados = useEfectos((s) => s.entintados)
  const coreos = useEfectos((s) => s.coreos)
  const tocados = useEfectos((s) => s.tocados)
  const entidadId = useSesion((s) => s.entidadId)
  const iluminadas = useSesion((s) => s.iluminadas)
  const sobrio = useSesion((s) => s.movimiento === 'sobrio')
  const svg = useRef<SVGSVGElement>(null)
  const destello = useRef<SVGRectElement>(null)

  // Solo la última coreografía de cada tipo: una nueva interrumpe a la anterior.
  const vigentes = useMemo(() => {
    const ult = new Map<string, Coreografia>()
    for (const c of coreos) ult.set(c.tipo, c)
    return [...ult.values()]
  }, [coreos])
  useEffect(() => {
    const vivas = new Set(vigentes.map((c) => c.clave))
    for (const c of coreos) if (!vivas.has(c.clave)) useEfectos.getState().terminar(c.clave)
  }, [coreos, vigentes])

  const todosFantasmas = useMemo(() => [...fantasmas.map((f) => ({ f, tinta: false })), ...entintados.map((f) => ({ f, tinta: true }))], [fantasmas, entintados])

  const posicionar = useCallback(() => {
    const el = svg.current
    if (!el) return
    const pos = (id: string): Punto | null => {
      if (!graph.hasNode(id)) return null
      const d = sigma.getNodeDisplayData(id)
      if (!d || d.hidden) return null
      const p = sigma.framedGraphToViewport(d)
      return { x: p.x, y: p.y, r: sigma.scaleSize(d.size) }
    }
    const posF = new Map<string, Punto>()
    // Fantasmas nuevos: junto a sus vecinos (centroide + desplazamiento); modificaciones: sobre el nodo.
    let k = 0
    for (const { f } of todosFantasmas) {
      const propio = pos(f.id)
      if (propio) {
        posF.set(f.id, propio)
        continue
      }
      const vs = f.vecinos.map(pos).filter((p): p is Punto => !!p)
      const { width, height } = sigma.getDimensions()
      const c = vs.length ? { x: vs.reduce((s, p) => s + p.x, 0) / vs.length, y: vs.reduce((s, p) => s + p.y, 0) / vs.length } : { x: width / 2, y: height / 2 }
      const ang = -Math.PI / 2 + k++ * 1.3
      posF.set(f.id, { x: c.x + Math.cos(ang) * 56, y: c.y + Math.sin(ang) * 56, r: 11 })
    }
    el.querySelectorAll<SVGGElement>('[data-nodo]').forEach((g) => {
      const p = pos(g.dataset.nodo!)
      g.style.display = p ? '' : 'none'
      if (!p) return
      g.setAttribute('transform', `translate(${p.x},${p.y})`)
      g.querySelectorAll<SVGCircleElement>('[data-radio]').forEach((c) => c.setAttribute('r', String(Math.max(8, p.r * Number(c.dataset.radio)))))
    })
    el.querySelectorAll<SVGGElement>('[data-fantasma]').forEach((g) => {
      const p = posF.get(g.dataset.fantasma!)
      g.style.display = p ? '' : 'none'
      if (!p) return
      g.setAttribute('transform', `translate(${p.x},${p.y})`)
      g.querySelectorAll<SVGCircleElement>('[data-radio]').forEach((c) => c.setAttribute('r', String(Math.max(10, p.r * Number(c.dataset.radio)))))
    })
    el.querySelectorAll<SVGLineElement>('[data-linea]').forEach((l) => {
      const a = posF.get(l.dataset.a!) ?? pos(l.dataset.a!)
      const b = pos(l.dataset.b!)
      l.style.display = a && b ? '' : 'none'
      if (!a || !b) return
      l.setAttribute('x1', String(a.x))
      l.setAttribute('y1', String(a.y))
      l.setAttribute('x2', String(b.x))
      l.setAttribute('y2', String(b.y))
    })
  }, [sigma, graph, todosFantasmas])

  useEffect(() => {
    sigma.on('afterRender', posicionar)
    return () => void sigma.off('afterRender', posicionar)
  }, [sigma, posicionar])
  useLayoutEffect(() => posicionar())

  // Destello de «exposición» al entintar.
  useEffect(() => {
    if (entintados.length === 0 || sobrio || !destello.current) return
    gsap.fromTo(destello.current, { opacity: 0.16 }, { opacity: 0, duration: 0.55, ease: 'power2.out' })
  }, [entintados, sobrio])

  return (
    <svg ref={svg} className="pointer-events-none absolute inset-0 z-[5] h-full w-full overflow-visible" aria-hidden>
      <rect ref={destello} x={0} y={0} width="100%" height="100%" fill="var(--tiza)" opacity={0} />
      {/* Resaltados persistentes */}
      {tocados.map((id) => (
        <g key={`t-${id}`} data-nodo={id}>
          <circle data-radio="1.45" r={10} fill="none" stroke="var(--cian-palido)" strokeWidth={1} strokeDasharray="1 3" />
        </g>
      ))}
      {iluminadas.map((id) => (
        <g key={`i-${id}`} data-nodo={id}>
          <circle data-radio="1.6" r={10} fill="none" stroke="var(--tiza)" strokeWidth={1.2} strokeOpacity={0.7} />
        </g>
      ))}
      {entidadId && (
        <g data-nodo={entidadId}>
          <circle data-radio="1.75" r={12} fill="none" stroke="var(--tiza)" strokeWidth={2} />
        </g>
      )}
      {/* Fantasmas */}
      {todosFantasmas.flatMap(({ f, tinta }) =>
        f.operacion === 'crear'
          ? f.vecinos.map((v) => (
              <line
                key={`l-${f.id}-${v}-${tinta}`}
                data-linea
                data-a={f.id}
                data-b={v}
                stroke={tinta ? 'var(--tiza)' : 'var(--ocre)'}
                strokeWidth={1.4}
                strokeDasharray={tinta ? undefined : '5 4'}
                opacity={tinta ? 0.5 : 0.85}
                className="aparecer"
              />
            ))
          : [],
      )}
      {todosFantasmas.map(({ f, tinta }, i) => (
        <FantasmaNodo key={`f-${f.id}-${tinta}`} f={f} tinta={tinta} sobrio={sobrio} indice={i} />
      ))}
      {vigentes.map((c) => (
        <Coreo key={c.clave} c={c} sobrio={sobrio} />
      ))}
    </svg>
  )
}
