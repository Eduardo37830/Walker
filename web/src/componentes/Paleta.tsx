// Paleta de comandos (Ctrl/⌘+K): buscar entidades, saltar a un año, crear snapshot, cambiar de rama o de vista.
import * as Dialog from '@radix-ui/react-dialog'
import { Command } from 'cmdk'
import { useEffect, useState } from 'react'
import { api } from '../api/cliente'
import { queryClient, useEntidades, useMundo, useRamas } from '../api/consultas'
import { useAvisos } from '../estado/avisos'
import { useSesion, type Vista } from '../estado/sesion'
import { formatearAnio } from '../lib/calendario'
import { irAEntidad } from '../lib/navegar'
import { useTipos } from '../lib/ontologia'
import { Glifo } from './Glifo'

export const VISTAS: { id: Vista; nombre: string }[] = [
  { id: 'grafo', nombre: 'Grafo' },
  { id: 'cronologia', nombre: 'Cronología' },
  { id: 'atlas', nombre: 'Atlas' },
  { id: 'leyes', nombre: 'Leyes' },
  { id: 'ontologia', nombre: 'Ontología' },
  { id: 'historial', nombre: 'Historial' },
  { id: 'salud', nombre: 'Salud' },
  { id: 'evaluacion', nombre: 'Evaluación' },
  { id: 'genesis', nombre: 'Génesis' },
]

/** «312», «-150», «312 TC» o «1050 EM» → año absoluto. */
function leerAnio(texto: string, eras: { abrev: string; inicio_absoluto: number }[]): number | null {
  const m = texto.trim().match(/^(-?\d{1,6})\s*([A-Za-zÁÉÍÓÚáéíóú]{1,6})?$/)
  if (!m) return null
  const n = Number(m[1])
  if (!m[2]) return n
  const era = eras.find((e) => e.abrev.toLowerCase() === m[2].toLowerCase())
  return era ? era.inicio_absoluto + n : null
}

const claseItem = 'flex cursor-pointer items-center gap-2 rounded-[4px] px-3 py-2 text-sm text-tiza data-[selected=true]:bg-realce'
const claseGrupo = '[&_[cmdk-group-heading]]:rotulo [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-2'

export function Paleta() {
  const abierta = useSesion((s) => s.paletaAbierta)
  const abrir = useSesion((s) => s.abrirPaleta)
  const mundoId = useSesion((s) => s.mundoId)
  const rama = useSesion((s) => s.rama)
  const { data: entidades } = useEntidades()
  const { data: mundo } = useMundo()
  const { data: ramas } = useRamas()
  const { color, raizDe } = useTipos()
  const [q, setQ] = useState('')

  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        abrir(!useSesion.getState().paletaAbierta)
      }
    }
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [abrir])

  const cerrar = () => {
    abrir(false)
    setQ('')
  }
  const s = useSesion.getState
  const anioBuscado = leerAnio(q, mundo?.calendario?.eras ?? [])

  return (
    <Dialog.Root open={abierta} onOpenChange={(o) => (o ? abrir(true) : cerrar())}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-abismo/60" />
        <Dialog.Content className="aparecer fixed left-1/2 top-[14vh] z-50 w-[min(38rem,calc(100%-2rem))] -translate-x-1/2 overflow-hidden rounded-plano bg-hondo shadow-2xl ring-1 ring-linea" aria-describedby={undefined}>
          <Dialog.Title className="solo-lector">Paleta de comandos</Dialog.Title>
          <Command label="Paleta de comandos" loop>
            <Command.Input
              value={q}
              onValueChange={setQ}
              placeholder="Busca una entidad, escribe un año (312 TC) o una acción…"
              className="w-full border-b border-linea bg-transparent px-4 py-3 text-base text-tiza outline-none placeholder:text-tiza-tenue"
            />
            <Command.List className="max-h-[50vh] overflow-y-auto p-1.5">
              <Command.Empty className="px-3 py-4 text-sm text-cian">Nada coincide.</Command.Empty>
              {anioBuscado !== null && mundoId && (
                <Command.Group heading="Tiempo" className={claseGrupo}>
                  <Command.Item
                    value={`ir al año ${q}`}
                    className={claseItem}
                    onSelect={() => {
                      s().fijarAnio(anioBuscado)
                      cerrar()
                    }}
                  >
                    Ir al año <span className="mono">{formatearAnio(anioBuscado, mundo?.calendario)}</span>
                  </Command.Item>
                </Command.Group>
              )}
              {mundoId && (
                <Command.Group heading="Entidades" className={claseGrupo}>
                  {(entidades ?? []).map((e) => (
                    <Command.Item
                      key={e.id}
                      value={`${e.nombre} ${e.id} ${e.tipo}`}
                      className={claseItem}
                      onSelect={() => {
                        irAEntidad(e.id)
                        cerrar()
                      }}
                    >
                      <Glifo raiz={raizDe(e.tipo)} color={color(e.tipo)} tamano={14} />
                      <span className="flex-1">{e.nombre}</span>
                      <span className="mono text-2xs text-cian">{e.tipo}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
              <Command.Group heading="Vistas" className={claseGrupo}>
                {VISTAS.map((v) => (
                  <Command.Item
                    key={v.id}
                    value={`ver ${v.nombre}`}
                    className={claseItem}
                    onSelect={() => {
                      s().verVista(v.id)
                      cerrar()
                    }}
                  >
                    Ver {v.nombre}
                  </Command.Item>
                ))}
              </Command.Group>
              {mundoId && (
                <Command.Group heading="Acciones" className={claseGrupo}>
                  <Command.Item
                    value="crear snapshot guardar"
                    className={claseItem}
                    onSelect={async () => {
                      cerrar()
                      const ahora = new Date()
                      const nombre = `manual ${String(ahora.getHours()).padStart(2, '0')}:${String(ahora.getMinutes()).padStart(2, '0')}`
                      try {
                        const sn = await api.crearSnapshot(mundoId, rama, nombre)
                        void queryClient.invalidateQueries({ queryKey: ['snapshots'] })
                        useAvisos.getState().avisar({ texto: `Snapshot «${sn.nombre}» creado.`, tono: 'info' })
                      } catch (e) {
                        useAvisos.getState().avisar({ texto: (e as Error).message, tono: 'error' })
                      }
                    }}
                  >
                    Crear snapshot ahora
                  </Command.Item>
                  {['canon', ...(ramas ?? []).filter((r) => r !== 'canon')]
                    .filter((r) => r !== rama)
                    .map((r) => (
                      <Command.Item
                        key={r}
                        value={`cambiar a rama ${r}`}
                        className={claseItem}
                        onSelect={() => {
                          s().elegirRama(r)
                          cerrar()
                        }}
                      >
                        Cambiar a la rama <span className="mono">{r}</span>
                      </Command.Item>
                    ))}
                </Command.Group>
              )}
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
