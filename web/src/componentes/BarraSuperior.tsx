// Barra superior (§14.4): Walker · mundo · géneros · rama · ⌘K.
import * as Menu from '@radix-ui/react-dropdown-menu'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { api, MODO_MOCK } from '../api/cliente'
import { queryClient, useMundo, useMundos, useRamas } from '../api/consultas'
import { useAvisos } from '../estado/avisos'
import { useConversacion } from '../estado/conversacion'
import { useSesion } from '../estado/sesion'
import { Sigilo } from './Sigilo'

const claseMenu = 'z-50 min-w-56 rounded-plano bg-abismo p-1 text-sm text-tiza shadow-2xl'
const claseItem = 'flex cursor-pointer items-center gap-2 rounded-[4px] px-2.5 py-1.5 outline-none data-[highlighted]:bg-realce'

function SelectorMundo() {
  const { data: mundos } = useMundos()
  const { data: mundo } = useMundo()
  const elegir = useSesion((s) => s.elegirMundo)
  const ver = useSesion((s) => s.verVista)
  return (
    <Menu.Root>
      <Menu.Trigger className="boton boton-fantasma max-w-[22rem] !px-2">
        <span className="rotulo hidden md:inline">Mundo</span>
        <span className="truncate font-semibold text-tiza">{mundo?.nombre ?? 'Elige un mundo'}</span>
        <span aria-hidden className="text-cian">▾</span>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className={claseMenu} sideOffset={6} align="start">
          {(mundos ?? []).map((m) => (
            <Menu.Item
              key={m.id}
              className={claseItem}
              onSelect={() => {
                elegir(m.id)
                useConversacion.getState().vaciar()
              }}
            >
              <span className="flex-1">{m.nombre}</span>
              <span className="mono text-2xs text-cian">{m.conteos.entidades} ent.</span>
            </Menu.Item>
          ))}
          {(mundos ?? []).length > 0 && <Menu.Separator className="my-1 h-px bg-linea" />}
          <Menu.Item className={claseItem} onSelect={() => ver('genesis')}>
            + Nuevo mundo (Génesis)
          </Menu.Item>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}

function SelectorRama() {
  const rama = useSesion((s) => s.rama)
  const elegir = useSesion((s) => s.elegirRama)
  const mundoId = useSesion((s) => s.mundoId)
  const { data: ramas } = useRamas()
  const [creando, setCreando] = useState(false)
  const [nombre, setNombre] = useState('')
  const crear = useMutation({
    mutationFn: (n: string) => api.crearRama(mundoId!, n, rama),
    onSuccess: (r) => {
      void queryClient.invalidateQueries({ queryKey: ['ramas'] })
      void queryClient.invalidateQueries({ queryKey: ['mundo'] })
      elegir(r.rama)
      setCreando(false)
      setNombre('')
      useAvisos.getState().avisar({ texto: `Rama «${r.rama}» creada desde ${rama}.`, tono: 'info' })
    },
    onError: (e) => useAvisos.getState().avisar({ texto: (e as Error).message, tono: 'error' }),
  })
  if (!mundoId) return null
  const todas = ['canon', ...(ramas ?? []).filter((r) => r !== 'canon')]
  return (
    <Menu.Root onOpenChange={(o) => !o && setCreando(false)}>
      <Menu.Trigger className="boton boton-fantasma !px-2">
        <span className="rotulo hidden md:inline">Rama</span>
        <span className="mono text-tiza">{rama}</span>
        <span aria-hidden className="text-cian">▾</span>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className={claseMenu} sideOffset={6} align="start">
          <Menu.RadioGroup value={rama} onValueChange={elegir}>
            {todas.map((r) => (
              <Menu.RadioItem key={r} value={r} className={claseItem}>
                <span className="w-3 text-cian">
                  <Menu.ItemIndicator>●</Menu.ItemIndicator>
                </span>
                <span className="mono">{r}</span>
              </Menu.RadioItem>
            ))}
          </Menu.RadioGroup>
          <Menu.Separator className="my-1 h-px bg-linea" />
          {creando ? (
            <form
              className="flex gap-1 p-1"
              onSubmit={(e) => {
                e.preventDefault()
                if (nombre.trim()) crear.mutate(nombre.trim())
              }}
            >
              <input
                autoFocus
                className="campo mono"
                placeholder="nombre_de_rama"
                value={nombre}
                onChange={(e) => setNombre(e.target.value)}
                onKeyDown={(e) => e.stopPropagation()}
                aria-label="Nombre de la nueva rama"
              />
              <button type="submit" className="boton" disabled={crear.isPending}>
                Crear
              </button>
            </form>
          ) : (
            <Menu.Item
              className={claseItem}
              onSelect={(e) => {
                e.preventDefault()
                setCreando(true)
              }}
            >
              + Nueva rama desde «{rama}»
            </Menu.Item>
          )}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}

export function BarraSuperior() {
  const { data: mundo } = useMundo()
  const movimiento = useSesion((s) => s.movimiento)
  const fijarMovimiento = useSesion((s) => s.fijarMovimiento)
  const abrirPaleta = useSesion((s) => s.abrirPaleta)
  const cajon = useSesion((s) => s.cajon)
  const abrirCajon = useSesion((s) => s.abrirCajon)
  const mac = typeof navigator !== 'undefined' && /Mac/.test(navigator.platform)
  return (
    <header className="flex h-[var(--barra-alto)] items-center gap-2 border-b border-linea bg-hondo px-3">
      <button
        type="button"
        className="boton boton-fantasma !px-1.5 lg:hidden"
        aria-label="Conversación"
        aria-expanded={cajon === 'conversacion'}
        onClick={() => abrirCajon(cajon === 'conversacion' ? null : 'conversacion')}
      >
        ☰
      </button>
      <div className="flex items-center gap-2 pr-2">
        <Sigilo tamano={30} />
        <span className="text-lg font-semibold tracking-tight text-tiza" style={{ fontVariationSettings: "'CASL' 1, 'MONO' 0" }}>
          Walker
        </span>
      </div>
      <span className="h-5 w-px bg-linea" aria-hidden />
      <SelectorMundo />
      {mundo && mundo.generos.length > 0 && (
        <span className="hidden truncate text-xs text-cian md:inline">{mundo.generos.map((g) => g.replace(/_/g, ' ')).join(' + ')}</span>
      )}
      <SelectorRama />
      <div className="ml-auto flex items-center gap-1.5">
        {MODO_MOCK && (
          <span className="mono rounded-plano border border-linea px-1.5 py-0.5 text-2xs text-cian" title="VITE_MOCK=1: datos simulados, sin backend">
            simulación
          </span>
        )}
        <button
          type="button"
          className="boton boton-fantasma text-xs"
          aria-pressed={movimiento === 'sobrio'}
          onClick={() => fijarMovimiento(movimiento === 'sobrio' ? 'pleno' : 'sobrio')}
          title="Modo de movimiento sobrio"
        >
          {movimiento === 'sobrio' ? 'Movimiento: sobrio' : 'Movimiento: pleno'}
        </button>
        <button type="button" className="boton text-xs" onClick={() => abrirPaleta(true)}>
          Buscar <kbd className="tecla">{mac ? '⌘' : 'Ctrl'} K</kbd>
        </button>
        <button
          type="button"
          className="boton boton-fantasma !px-1.5 xl:hidden"
          aria-label="Inspector"
          aria-expanded={cajon === 'inspector'}
          onClick={() => abrirCajon(cajon === 'inspector' ? null : 'inspector')}
        >
          ◧
        </button>
      </div>
    </header>
  )
}
