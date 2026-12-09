// Grafo del mundo (Sigma v3 + graphology). Posiciones estables (grafo completo) y estado del año
// (GET /grafo?anio=): nodos no vivos a contorno, aristas no vigentes ocultas.
import { createNodeBorderProgram } from '@sigma/node-border'
import { createNodeImageProgram } from '@sigma/node-image'
import Graph from 'graphology'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import FA2Layout from 'graphology-layout-forceatlas2/worker'
import { useEffect, useMemo, useRef, useState } from 'react'
import Sigma from 'sigma'
import { createNodeCompoundProgram, NodeCircleProgram } from 'sigma/rendering'
import type { NodeDisplayData, PartialButFor } from 'sigma/types'
import type { Settings } from 'sigma/settings'
import { useGrafoAnio, useGrafoCompleto, useMundo } from '../api/consultas'
import type { Grafo as DatosGrafo } from '../api/tipos'
import { CapaEfectos } from '../componentes/CapaEfectos'
import { Glifo } from '../componentes/Glifo'
import { useConversacion } from '../estado/conversacion'
import { useEfectos } from '../estado/efectos'
import { useSesion } from '../estado/sesion'
import { formatearAnio } from '../lib/calendario'
import { glifoDataUri } from '../lib/glifos'
import { irAEntidad } from '../lib/navegar'
import { humanizar, useTipos } from '../lib/ontologia'
import { conAlfa, token } from '../lib/tokens'
import { useDebounce } from '../lib/useDebounce'

const posiciones = new Map<string, Map<string, { x: number; y: number }>>()

const tamano = (grado: number) => Math.min(19, 5 + Math.sqrt(grado) * 2.6)

const ProgramaGlifo = createNodeCompoundProgram([
  NodeCircleProgram,
  createNodeImageProgram({ drawingMode: 'color', colorAttribute: 'pictoColor', padding: 0.2, keepWithinCircle: true, size: { mode: 'force', value: 96 } }),
])
const ProgramaContorno = createNodeBorderProgram({
  borders: [
    { size: { value: 1.6, mode: 'pixels' }, color: { attribute: 'color' } },
    { size: { fill: true }, color: { attribute: 'fillColor' } },
  ],
})

function dibujarHover(ctx: CanvasRenderingContext2D, d: PartialButFor<NodeDisplayData, 'x' | 'y' | 'size' | 'label' | 'color'>, s: Settings) {
  const fs = s.labelSize + 1
  ctx.font = `600 ${fs}px ${s.labelFont}`
  const label = d.label ?? ''
  const w = ctx.measureText(label).width
  ctx.fillStyle = token('--azul-hondo')
  ctx.beginPath()
  ctx.roundRect(d.x + d.size + 5, d.y - fs / 2 - 6, w + 14, fs + 12, 4)
  ctx.fill()
  ctx.strokeStyle = token('--tiza')
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.arc(d.x, d.y, d.size + 3.5, 0, Math.PI * 2)
  ctx.stroke()
  ctx.fillStyle = token('--tiza')
  ctx.fillText(label, d.x + d.size + 12, d.y + fs / 3)
}

interface EstadoVisual {
  vivos: Set<string> | null
  vigentes: Set<string> | null
  seleccion: string | null
  vecinos: Set<string>
  iluminadas: Set<string>
  filtro: Set<string>
  anim: Map<string, number>
}

function vivosLocales(d: DatosGrafo, anio: number) {
  const vivos = new Set<string>()
  for (const n of d.nodos) if ((n.nace_en === null || n.nace_en <= anio) && (n.muere_en === null || anio <= n.muere_en)) vivos.add(n.id)
  const vigentes = new Set<string>()
  for (const a of d.aristas) if ((a.valido_desde === null || a.valido_desde <= anio) && (a.valido_hasta === null || anio <= a.valido_hasta)) vigentes.add(a.id)
  return { vivos, vigentes }
}

function hash(s: string) {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619)
  return h >>> 0
}

function disponer(graph: Graph, nuevos: string[], todos: boolean) {
  if (nuevos.length === 0) return Promise.resolve()
  if (todos) {
    const n = graph.order
    // Posiciones iniciales deterministas (hash del id): el mismo mundo se dibuja igual en cada toma.
    graph.forEachNode((id, a) => {
      const h1 = hash(id)
      const h2 = hash(id + '·')
      const ang = (h1 / 0xffffffff) * Math.PI * 2
      const r = Math.sqrt(h2 / 0xffffffff) * Math.sqrt(n) * 10
      graph.mergeNodeAttributes(id, { x: Math.cos(ang) * r + (a.x || 0), y: Math.sin(ang) * r })
    })
  } else {
    for (const id of nuevos) {
      const vs = graph.neighbors(id).filter((v) => !nuevos.includes(v))
      const ang = (hash(id) / 0xffffffff) * Math.PI * 2
      const base = vs.length
        ? vs.reduce((p, v) => ({ x: p.x + graph.getNodeAttribute(v, 'x') / vs.length, y: p.y + graph.getNodeAttribute(v, 'y') / vs.length }), { x: 0, y: 0 })
        : { x: 0, y: 0 }
      graph.mergeNodeAttributes(id, { x: base.x + Math.cos(ang) * 8, y: base.y + Math.sin(ang) * 8 })
    }
    graph.forEachNode((id) => graph.setNodeAttribute(id, 'fixed', !nuevos.includes(id)))
  }
  const settings = { ...forceAtlas2.inferSettings(graph), gravity: 0.6, scalingRatio: 14, adjustSizes: false, barnesHutOptimize: graph.order > 300 }
  if (graph.order > 400) {
    // Grafos grandes: ForceAtlas2 en un web worker durante un tiempo acotado.
    const fa2 = new FA2Layout(graph, { settings })
    fa2.start()
    return new Promise<void>((r) =>
      setTimeout(() => {
        fa2.kill()
        graph.forEachNode((id) => graph.removeNodeAttribute(id, 'fixed'))
        r()
      }, 2500),
    )
  }
  forceAtlas2.assign(graph, { iterations: todos ? 400 : 80, settings })
  graph.forEachNode((id) => graph.removeNodeAttribute(id, 'fixed'))
  return Promise.resolve()
}

function Leyenda({ raices, filtro, alternar }: { raices: { raiz: string; tipo: string; n: number }[]; filtro: Set<string>; alternar: (r: string) => void }) {
  const { color } = useTipos()
  return (
    <fieldset className="absolute left-3 top-3 z-10 flex max-w-[calc(100%-1.5rem)] flex-wrap gap-1 rounded-plano bg-hondo/85 p-1.5">
      <legend className="solo-lector">Filtrar por tipo</legend>
      {raices.map(({ raiz, tipo, n }) => {
        const activo = filtro.size === 0 || filtro.has(raiz)
        return (
          <button
            key={raiz}
            type="button"
            aria-pressed={filtro.has(raiz)}
            onClick={() => alternar(raiz)}
            className={`inline-flex items-center gap-1 rounded-plano px-1.5 py-0.5 text-2xs transition-opacity duration-150 hover:bg-realce ${activo ? 'opacity-100' : 'opacity-45'}`}
            title={`Mostrar solo ${humanizar(raiz)} (y subtipos)`}
          >
            <Glifo raiz={raiz} color={color(tipo)} tamano={12} />
            <span className="text-tiza">{humanizar(raiz)}</span>
            <span className="mono text-cian">{n}</span>
          </button>
        )
      })}
    </fieldset>
  )
}

export function VistaGrafo() {
  const { data: completo, isLoading, isError, refetch } = useGrafoCompleto()
  const anio = useSesion((s) => s.anio)
  const anioQ = useDebounce(anio, 140)
  const { data: delAnio } = useGrafoAnio(anioQ)
  const { data: mundo } = useMundo()
  const mundoId = useSesion((s) => s.mundoId)
  const rama = useSesion((s) => s.rama)
  const entidadId = useSesion((s) => s.entidadId)
  const iluminadas = useSesion((s) => s.iluminadas)
  const sobrio = useSesion((s) => s.movimiento === 'sobrio')
  const { color, cargada } = useTipos()
  const contenedor = useRef<HTMLDivElement>(null)
  const lienzo = useRef<HTMLDivElement>(null)
  const graphRef = useRef<Graph | null>(null)
  const [sigma, setSigma] = useState<Sigma | null>(null)
  const [grafoVivo, setGrafoVivo] = useState<Graph | null>(null)
  const [filtro, setFiltro] = useState<Set<string>>(new Set())
  const [listo, setListo] = useState(0)
  const visual = useRef<EstadoVisual>({ vivos: null, vigentes: null, seleccion: null, vecinos: new Set(), iluminadas: new Set(), filtro: new Set(), anim: new Map() })
  const clavePos = `${mundoId}|${rama}`

  // Instancia de Sigma (una por montaje).
  useEffect(() => {
    const graph = new Graph({ multi: true, type: 'directed' })
    graphRef.current = graph
    const s = new Sigma(graph, lienzo.current!, {
      allowInvalidContainer: true,
      renderEdgeLabels: false,
      defaultNodeType: 'glifo',
      defaultEdgeType: 'line',
      nodeProgramClasses: { glifo: ProgramaGlifo, contorno: ProgramaContorno },
      labelFont: 'Recursive Variable, system-ui, sans-serif',
      labelSize: 12,
      labelWeight: '500',
      labelColor: { attribute: 'labelColor', color: token('--tiza') },
      labelDensity: 0.9,
      labelRenderedSizeThreshold: 9,
      defaultDrawNodeHover: dibujarHover,
      zIndex: true,
      minCameraRatio: 0.08,
      maxCameraRatio: 6,
      stagePadding: 40,
      nodeReducer: (n, d) => {
        const v = visual.current
        const r: Partial<NodeDisplayData> & Record<string, unknown> = { ...d }
        if (v.filtro.size && !v.filtro.has(d.raiz as string)) return { ...r, hidden: true }
        const vivo = v.vivos ? v.vivos.has(n) : true
        if (!vivo) {
          r.type = 'contorno'
          r.color = conAlfa(d.color as string, 0.75)
          r.labelColor = conAlfa(token('--tiza'), 0.5)
          r.zIndex = 0
        } else r.zIndex = 1
        if (v.iluminadas.has(n)) Object.assign(r, { forceLabel: true, zIndex: 2 })
        if (v.vecinos.has(n)) r.forceLabel = true
        if (v.seleccion === n) Object.assign(r, { forceLabel: true, zIndex: 3, size: (d.size as number) * 1.3 })
        const f = v.anim.get(n)
        if (f !== undefined) r.size = (r.size as number) * f
        return r
      },
      edgeReducer: (e, d) => {
        const v = visual.current
        if (v.vigentes && !v.vigentes.has(e)) return { ...d, hidden: true }
        const ext = graph.extremities(e)
        const conSel = v.seleccion !== null && ext.includes(v.seleccion)
        const conIl = ext.every((x) => v.iluminadas.has(x))
        return {
          ...d,
          color: conSel || conIl ? conAlfa(token('--tiza'), 0.85) : conAlfa(token('--cian-palido'), 0.32),
          size: conSel ? 1.8 : 1,
          zIndex: conSel ? 2 : 0,
        }
      },
    })
    s.on('clickNode', ({ node }) => irAEntidad(node))
    s.on('enterNode', () => lienzo.current && (lienzo.current.style.cursor = 'pointer'))
    s.on('leaveNode', () => lienzo.current && (lienzo.current.style.cursor = ''))
    // Retícula de plano: se mueve con la cámara y se densifica al acercar.
    const camara = s.getCamera()
    const alMoverCamara = () => {
      const el = contenedor.current
      if (!el) return
      let paso = 28 / camara.ratio
      while (paso > 56) paso /= 2
      while (paso < 14) paso *= 2
      const o = s.framedGraphToViewport({ x: 0.5, y: 0.5 })
      el.style.setProperty('--paso', `${paso.toFixed(2)}px`)
      el.style.backgroundPosition = `${o.x}px ${o.y}px`
    }
    camara.on('updated', alMoverCamara)
    alMoverCamara()
    setSigma(s)
    setGrafoVivo(graph)
    return () => {
      camara.removeListener('updated', alMoverCamara)
      s.kill()
      setSigma(null)
    }
  }, [])

  // Sincroniza nodos y aristas con el grafo completo.
  useEffect(() => {
    const graph = graphRef.current
    if (!graph || !completo || !sigma || !cargada) return
    let cancelado = false
    const cache = posiciones.get(clavePos) ?? new Map()
    posiciones.set(clavePos, cache)
    const ids = new Set(completo.nodos.map((n) => n.id))
    graph.forEachNode((n) => void (!ids.has(n) && graph.dropNode(n)))
    const nuevos: string[] = []
    const fondo = token('--azul-hondo')
    for (const n of completo.nodos) {
      const attrs = { label: n.nombre, tipo: n.tipo, raiz: n.raiz, size: tamano(n.grado), color: color(n.tipo), image: glifoDataUri(n.raiz), pictoColor: fondo, fillColor: fondo }
      if (graph.hasNode(n.id)) graph.mergeNodeAttributes(n.id, attrs)
      else {
        const p = cache.get(n.id)
        graph.addNode(n.id, { ...attrs, x: p?.x ?? 0, y: p?.y ?? 0 })
        if (!p) nuevos.push(n.id)
      }
    }
    const idsA = new Set(completo.aristas.map((a) => a.id))
    graph.forEachEdge((e) => void (!idsA.has(e) && graph.dropEdge(e)))
    for (const a of completo.aristas) {
      if (!graph.hasNode(a.fuente) || !graph.hasNode(a.destino)) continue
      if (!graph.hasEdge(a.id)) graph.addEdgeWithKey(a.id, a.fuente, a.destino, { predicado: a.predicado })
    }
    const todos = nuevos.length === graph.order
    void disponer(graph, nuevos, todos).then(() => {
      if (cancelado) return
      graph.forEachNode((id, a) => cache.set(id, { x: a.x, y: a.y }))
      sigma.refresh()
      if (todos) sigma.getCamera().setState({ x: 0.5, y: 0.5, ratio: 1, angle: 0 })
      setListo((x) => x + 1)
    })
    return () => {
      cancelado = true
    }
  }, [completo, sigma, color, cargada, clavePos])

  // Estado del año: local al instante (cursor fluido), el del servidor cuando llega.
  useEffect(() => {
    if (!completo || !sigma) return
    const v = visual.current
    const previos = v.vivos
    if (anio === null) {
      v.vivos = null
      v.vigentes = null
    } else if (delAnio && delAnio.anio === anio) {
      v.vivos = new Set(delAnio.nodos.filter((n) => n.vivo).map((n) => n.id))
      v.vigentes = new Set(delAnio.aristas.filter((a) => a.vigente).map((a) => a.id))
    } else {
      const l = vivosLocales(completo, anio)
      v.vivos = l.vivos
      v.vigentes = l.vigentes
    }
    // Nacen y mueren: un pulso corto de tamaño (canvas), salvo en modo sobrio.
    if (!sobrio && previos && v.vivos) {
      const cambian = [...v.vivos].filter((n) => !previos.has(n))
      if (cambian.length && cambian.length < 200) {
        const t0 = performance.now()
        const paso = (t: number) => {
          const k = Math.min(1, (t - t0) / 380)
          const f = 0.45 + 0.55 * (1 - (1 - k) ** 3)
          for (const n of cambian) v.anim.set(n, f)
          sigma.refresh({ skipIndexation: true })
          if (k < 1) requestAnimationFrame(paso)
          else cambian.forEach((n) => v.anim.delete(n))
        }
        requestAnimationFrame(paso)
      }
    }
    sigma.refresh({ skipIndexation: true })
  }, [anio, delAnio, completo, sigma, sobrio, listo])

  // Selección, iluminadas y filtro.
  useEffect(() => {
    const graph = graphRef.current
    if (!sigma || !graph) return
    const v = visual.current
    v.seleccion = entidadId && graph.hasNode(entidadId) ? entidadId : null
    v.vecinos = new Set(v.seleccion ? graph.neighbors(v.seleccion) : [])
    v.iluminadas = new Set(iluminadas)
    v.filtro = filtro
    sigma.refresh({ skipIndexation: true })
  }, [entidadId, iluminadas, filtro, sigma, listo])

  // Con la hoja de cambios abierta, encuadra lo propuesto en la parte visible (a la izquierda de la hoja).
  const hojaAbierta = useConversacion((s) => s.hojaAbierta && !!s.interrupt)
  const fantasmas = useEfectos((s) => s.fantasmas)
  useEffect(() => {
    const graph = graphRef.current
    if (!sigma || !graph || !hojaAbierta || fantasmas.length === 0) return
    const ids = [...new Set(fantasmas.flatMap((f) => [f.id, ...f.vecinos]))].filter((id) => graph.hasNode(id))
    const pts = ids.map((id) => sigma.getNodeDisplayData(id)).filter((d): d is NodeDisplayData => !!d)
    if (pts.length === 0) return
    const { width, height } = sigma.getDimensions()
    const libre = width - Math.min(36 * 15, width - 24) - 24
    if (libre < 260) return
    const p = { x: pts.reduce((s, d) => s + d.x, 0) / pts.length, y: pts.reduce((s, d) => s + d.y, 0) / pts.length }
    const cam = sigma.getCamera().getState()
    const q = sigma.viewportToFramedGraph({ x: libre / 2, y: height / 2 })
    void sigma.getCamera().animate({ x: p.x + (cam.x - q.x), y: p.y + (cam.y - q.y) }, { duration: sobrio ? 0 : 450, easing: 'cubicInOut' })
  }, [hojaAbierta, fantasmas, sigma, sobrio])

  // Lleva la cámara a la entidad seleccionada si está fuera de la vista.
  useEffect(() => {
    if (!sigma || !entidadId) return
    const d = sigma.getNodeDisplayData(entidadId)
    if (!d) return
    const p = sigma.framedGraphToViewport(d)
    const { width, height } = sigma.getDimensions()
    if (p.x > 40 && p.x < width - 40 && p.y > 40 && p.y < height - 40) return
    void sigma.getCamera().animate({ x: d.x, y: d.y }, { duration: sobrio ? 0 : 420, easing: 'cubicInOut' })
  }, [entidadId, sigma, sobrio, listo])

  const raices = useMemo(() => {
    const m = new Map<string, { raiz: string; tipo: string; n: number }>()
    for (const n of completo?.nodos ?? []) {
      const r = m.get(n.raiz) ?? { raiz: n.raiz, tipo: n.raiz, n: 0 }
      r.n++
      m.set(n.raiz, r)
    }
    return [...m.values()].sort((a, b) => b.n - a.n)
  }, [completo])

  const nVivos = anio !== null && completo ? vivosLocales(completo, anio).vivos.size : completo?.nodos.length
  const tocados = useEfectos((s) => s.tocados)

  return (
    <div ref={contenedor} className="reticula relative h-full w-full overflow-hidden">
      <div ref={lienzo} className="absolute inset-0" aria-label="Grafo del mundo: usa el Atlas para recorrerlo con teclado" role="img" />
      {sigma && grafoVivo && <CapaEfectos sigma={sigma} graph={grafoVivo} />}
      {completo && completo.nodos.length > 0 && (
        <Leyenda
          raices={raices}
          filtro={filtro}
          alternar={(r) =>
            setFiltro((f) => {
              const n = new Set(f)
              if (n.has(r)) n.delete(r)
              else n.add(r)
              return n
            })
          }
        />
      )}
      <div className="pointer-events-none absolute bottom-3 left-3 z-10 text-2xs text-cian">
        {completo && (
          <span className="mono">
            {nVivos} de {completo.nodos.length} entidades vivas en {formatearAnio(anio, mundo?.calendario)}
            {tocados.length > 0 && ` · ${tocados.length} tocadas por el último cambio`}
          </span>
        )}
      </div>
      <div className="absolute bottom-3 right-3 z-10 flex flex-col gap-1">
        <button type="button" className="boton !px-2" aria-label="Acercar" onClick={() => sigma?.getCamera().animatedZoom({ duration: 200 })}>
          +
        </button>
        <button type="button" className="boton !px-2" aria-label="Alejar" onClick={() => sigma?.getCamera().animatedUnzoom({ duration: 200 })}>
          −
        </button>
        <button type="button" className="boton !px-2" aria-label="Encuadrar todo" onClick={() => sigma?.getCamera().animatedReset({ duration: 300 })}>
          ⤢
        </button>
      </div>
      {isLoading && <p className="absolute inset-0 flex items-center justify-center text-sm text-cian">Cargando el grafo…</p>}
      {isError && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-sm text-tiza">
          No pude cargar el grafo.
          <button type="button" className="boton" onClick={() => refetch()}>
            Reintentar
          </button>
        </div>
      )}
      {completo && completo.nodos.length === 0 && (
        <p className="lore absolute inset-0 flex items-center justify-center p-8 text-center text-cian">
          Este mundo aún no tiene entidades. Pídele a Walker que cree la primera.
        </p>
      )}
    </div>
  )
}
