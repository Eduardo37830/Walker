// Conversación con Walker: mensajes con citas como chips, pista de agentes y entrada.
import { useEffect, useMemo, useRef } from 'react'
import Markdown, { defaultUrlTransform } from 'react-markdown'
import { MODO_MOCK } from '../api/cliente'
import type { Cita } from '../api/tipos'
import { detener, enviar, useConversacion, type Mensaje } from '../estado/conversacion'
import { useSesion } from '../estado/sesion'
import { useSigilo } from '../estado/sigilo'
import { citasAMarkdown, leerHrefCita, ocultarCitaIncompleta } from '../lib/citas'
import { ChipCita } from './ChipCita'
import { PistaAgentes } from './PistaAgentes'

const transformarUrl = (url: string) => (url.startsWith('cita:') ? url : defaultUrlTransform(url))

export function TextoConCitas({ texto, enCurso = false }: { texto: string; citas?: Cita[]; enCurso?: boolean }) {
  const md = useMemo(() => citasAMarkdown(enCurso ? ocultarCitaIncompleta(texto) : texto), [texto, enCurso])
  return (
    <Markdown
      urlTransform={transformarUrl}
      components={{
        a: ({ href, children }) => {
          const cita = leerHrefCita(href)
          if (cita) return <ChipCita cita={cita} />
          return (
            <a href={href} className="underline decoration-cian underline-offset-2" target="_blank" rel="noreferrer">
              {children}
            </a>
          )
        },
        p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
      }}
    >
      {md}
    </Markdown>
  )
}

function Burbuja({ m, alReintentar }: { m: Mensaje; alReintentar: () => void }) {
  if (m.rol === 'usuario')
    return (
      <div className="aparecer ml-6 self-end rounded-plano bg-realce px-3 py-2 text-sm text-tiza">
        {m.genesis && <span className="rotulo mb-0.5 block">Premisa</span>}
        {m.texto}
      </div>
    )
  return (
    <div className="aparecer mr-2 text-[0.95rem]">
      {(m.texto || m.enCurso) && (
        <div className="lore text-tiza">
          <TextoConCitas texto={m.texto} citas={m.citas} enCurso={m.enCurso} />
          {m.enCurso && <span className="latido ml-0.5 inline-block h-[1em] w-[2px] translate-y-[2px] bg-tiza" aria-hidden />}
        </div>
      )}
      {m.error && (
        <div role="alert" className="mt-1 rounded-plano border-l-2 border-carmin bg-carmin-velo px-3 py-2 text-sm text-tiza">
          <p>{m.error}</p>
          <button type="button" className="boton mt-2" onClick={alReintentar}>
            Reintentar
          </button>
        </div>
      )}
    </div>
  )
}

const EJEMPLOS_MOCK = [
  '¿Quién gobernaba Vaelm cuando cayó la Primera Luna?',
  'La diosa de las mareas muere en la Batalla de los Tres Soles',
  'Haz que Tavi use la Marea Rota sin pagar el precio',
]

function Vacio() {
  const fijar = useSesion((s) => s.fijarBorrador)
  return (
    <div className="flex flex-col gap-3 px-1 pt-2 text-sm text-cian">
      <p className="lore text-tiza">Pregúntale algo al canon, narra un suceso o pide una regla nueva. Walker te mostrará cada cambio antes de escribirlo.</p>
      {MODO_MOCK && (
        <ul className="flex flex-col gap-1.5">
          {EJEMPLOS_MOCK.map((e) => (
            <li key={e}>
              <button type="button" className="boton boton-fantasma w-full justify-start text-left" onClick={() => {
                  fijar(e)
                  document.getElementById('entrada-chat')?.focus()
                }}>
                <span aria-hidden>›</span> {e}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Entrada() {
  const borrador = useSesion((s) => s.borradorChat)
  const fijar = useSesion((s) => s.fijarBorrador)
  const mundoId = useSesion((s) => s.mundoId)
  const transmitiendo = useConversacion((s) => s.transmitiendo)
  const pendiente = useConversacion((s) => !!s.interrupt)
  const tecla = useSigilo((s) => s.tecla)
  const ref = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [borrador])

  const mandar = () => {
    if (!borrador.trim() || transmitiendo || pendiente) return
    enviar(borrador)
    fijar('')
  }
  const bloqueado = pendiente || !mundoId
  return (
    <form
      className="border-t border-linea p-3"
      onSubmit={(e) => {
        e.preventDefault()
        mandar()
      }}
    >
      <label htmlFor="entrada-chat" className="solo-lector">
        Mensaje para Walker
      </label>
      <textarea
        id="entrada-chat"
        ref={ref}
        rows={2}
        value={borrador}
        disabled={bloqueado}
        placeholder={
          !mundoId ? 'Crea o elige un mundo para conversar' : pendiente ? 'Decide la propuesta pendiente antes de seguir' : 'Escribe a Walker…'
        }
        onChange={(e) => {
          fijar(e.target.value)
          tecla()
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            mandar()
          }
        }}
        className="campo resize-none text-sm leading-relaxed"
      />
      <div className="mt-2 flex items-center justify-between text-2xs text-cian">
        <span>
          <kbd className="tecla">Enter</kbd> envía · <kbd className="tecla">Shift</kbd>+<kbd className="tecla">Enter</kbd> salto
        </span>
        {transmitiendo ? (
          <button type="button" className="boton" onClick={detener}>
            Detener
          </button>
        ) : (
          <button type="submit" className="boton" disabled={!borrador.trim() || bloqueado}>
            Enviar
          </button>
        )}
      </div>
    </form>
  )
}

function TarjetaPendiente() {
  const it = useConversacion((s) => s.interrupt)
  const abrir = useConversacion((s) => s.abrirHoja)
  if (!it) return null
  return (
    <div className="mx-3 mb-2 rounded-plano border border-ocre bg-ocre-velo p-2.5 text-sm">
      <p className="rotulo !text-ocre">Propuesta pendiente</p>
      <p className="mt-1 text-tiza">{it.resumen}</p>
      <button type="button" className="boton boton-decision mt-2" onClick={() => abrir(true)}>
        Revisar la hoja de cambios
      </button>
    </div>
  )
}

export function Conversacion() {
  const mensajes = useConversacion((s) => s.mensajes)
  const lista = useRef<HTMLDivElement>(null)
  const pegado = useRef(true)

  useEffect(() => {
    const el = lista.current
    if (el && pegado.current) el.scrollTop = el.scrollHeight
  }, [mensajes])

  const reintentar = () => {
    const ultimo = [...mensajes].reverse().find((m) => m.rol === 'usuario')
    if (ultimo) enviar(ultimo.texto, { genesis: ultimo.genesis })
  }

  return (
    <section aria-label="Conversación" className="flex h-full min-h-0 flex-col bg-hondo">
      <header className="flex items-center justify-between px-3 pb-1 pt-3">
        <h2 className="rotulo">Conversación</h2>
        {mensajes.length > 0 && (
          <button type="button" className="boton boton-fantasma !px-2 !py-0.5 text-2xs" onClick={() => useConversacion.getState().vaciar()}>
            Nueva
          </button>
        )}
      </header>
      <div
        ref={lista}
        className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-3 py-2"
        onScroll={(e) => {
          const el = e.currentTarget
          pegado.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40
        }}
        aria-live="off"
      >
        {mensajes.length === 0 ? <Vacio /> : mensajes.map((m) => <Burbuja key={m.id} m={m} alReintentar={reintentar} />)}
      </div>
      <div className="max-h-[42%] shrink-0 overflow-y-auto">
        <PistaAgentes />
      </div>
      <TarjetaPendiente />
      <Entrada />
    </section>
  )
}
