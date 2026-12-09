// Walker · estudio local de construcción de mundos. Diseño de pantalla de WALKER.md §14.4:
// barra superior, conversación | lienzo | inspector, cronoscopio abajo. En pantallas angostas,
// conversación e inspector pasan a cajones.
import { QueryClientProvider } from '@tanstack/react-query'
import { useEffect } from 'react'
import { MENSAJE_SIN_API, MODO_MOCK } from './api/cliente'
import { queryClient, useMundo, useMundos, useSalud } from './api/consultas'
import { Avisos } from './componentes/Avisos'
import { BarraSuperior } from './componentes/BarraSuperior'
import { Conversacion } from './componentes/Conversacion'
import { Cronoscopio } from './componentes/Cronoscopio'
import { Inspector } from './componentes/Inspector'
import { Lienzo } from './componentes/Lienzo'
import { Paleta } from './componentes/Paleta'
import { useConversacion } from './estado/conversacion'
import { useEfectos } from './estado/efectos'
import { useSesion } from './estado/sesion'
import { useSigilo } from './estado/sigilo'

function Conexion() {
  const { data, isError, refetch, isFetching } = useSalud()
  const conexion = useSigilo((s) => s.conexion)
  const ok = !isError && (data ? data.ok && data.llm.ok : true)
  useEffect(() => {
    if (data || isError) conexion(ok)
  }, [ok, data, isError, conexion])
  // Siempre ocupa su fila de la rejilla (vacía si hay conexión).
  if (ok) return <div />
  const mensaje = isError
    ? MENSAJE_SIN_API
    : !data?.llm.ok
      ? 'LM Studio no responde en localhost:1234. Inicia el servidor y reintenta.'
      : 'La API informa que no está lista. Revisa su consola y reintenta.'
  return (
    <div role="alert" className="flex items-center gap-3 border-b border-carmin bg-carmin-velo px-4 py-2 text-sm text-tiza">
      <span className="font-semibold text-carmin-claro">Desconectado</span>
      <span className="min-w-0 flex-1">{mensaje}</span>
      <button type="button" className="boton" onClick={() => refetch()} disabled={isFetching}>
        {isFetching ? 'Probando…' : 'Reintentar'}
      </button>
    </div>
  )
}

/** Mundo inicial, año inicial y limpieza al cambiar de mundo o rama. */
function Sincronizar() {
  const { data: mundos } = useMundos()
  const mundoId = useSesion((s) => s.mundoId)
  const rama = useSesion((s) => s.rama)
  const elegir = useSesion((s) => s.elegirMundo)
  const { data: mundo } = useMundo()
  const anio = useSesion((s) => s.anio)
  const fijarAnio = useSesion((s) => s.fijarAnio)
  const movimiento = useSesion((s) => s.movimiento)

  useEffect(() => {
    if (!mundos) return
    if (mundoId && !mundos.some((m) => m.id === mundoId)) elegir(mundos[0]?.id ?? null)
    else if (!mundoId && mundos.length) elegir(mundos[0].id)
    else if (!mundoId && mundos.length === 0) useSesion.getState().verVista('genesis')
  }, [mundos, mundoId, elegir])

  useEffect(() => {
    if (anio === null && mundo?.rango) fijarAnio(mundo.rango.max)
  }, [mundo, anio, fijarAnio])

  useEffect(() => {
    // Tras una Génesis aprobada el stream sigue abierto (falta la respuesta): no se vacía.
    if (useConversacion.getState().transmitiendo) return
    useConversacion.getState().vaciar()
    useEfectos.setState({ fantasmas: [], entintados: [], coreos: [], tocados: [] })
  }, [mundoId, rama])

  useEffect(() => {
    document.documentElement.dataset.movimiento = movimiento
  }, [movimiento])

  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        const s = useSesion.getState()
        if (s.cajon) s.abrirCajon(null)
      }
    }
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [])
  return null
}

function Estudio() {
  const cajon = useSesion((s) => s.cajon)
  const abrirCajon = useSesion((s) => s.abrirCajon)
  return (
    <div className="grid h-full grid-rows-[auto_auto_minmax(0,1fr)_var(--crono-alto)]">
      <BarraSuperior />
      <Conexion />
      <div className="relative grid min-h-0 grid-cols-1 lg:grid-cols-[var(--col-izq)_minmax(0,1fr)] xl:grid-cols-[var(--col-izq)_minmax(0,1fr)_var(--col-der)]">
        {cajon && <button type="button" aria-label="Cerrar panel" className="fixed inset-0 z-30 bg-abismo/50 xl:hidden" onClick={() => abrirCajon(null)} />}
        <aside
          className={`z-40 min-h-0 transition-transform duration-[var(--dur-trans)] ease-plano max-lg:fixed max-lg:bottom-[var(--crono-alto)] max-lg:left-0 max-lg:top-[var(--barra-alto)] max-lg:w-[min(var(--col-izq),88vw)] max-lg:shadow-2xl ${
            cajon === 'conversacion' ? '' : 'max-lg:-translate-x-full max-lg:invisible'
          }`}
        >
          <Conversacion />
        </aside>
        <main className="min-h-0 min-w-0 border-x border-linea bg-prusia">
          <Lienzo />
        </main>
        <aside
          className={`z-40 min-h-0 transition-transform duration-[var(--dur-trans)] ease-plano max-xl:fixed max-xl:bottom-[var(--crono-alto)] max-xl:right-0 max-xl:top-[var(--barra-alto)] max-xl:w-[min(var(--col-der),88vw)] max-xl:shadow-2xl ${
            cajon === 'inspector' ? '' : 'max-xl:invisible max-xl:translate-x-full'
          }`}
        >
          <Inspector />
        </aside>
      </div>
      <footer className="min-h-0 border-t border-linea">
        <Cronoscopio />
      </footer>
      <Paleta />
      <Avisos />
      <Sincronizar />
      {MODO_MOCK && <span className="solo-lector">Modo de simulación activo: los datos no vienen de la API.</span>}
    </div>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Estudio />
    </QueryClientProvider>
  )
}
