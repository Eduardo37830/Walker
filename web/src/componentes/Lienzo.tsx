// Lienzo central con pestañas de vistas (Radix Tabs). La hoja de cambios flota sobre él.
import * as Tabs from '@radix-ui/react-tabs'
import { useConversacion } from '../estado/conversacion'
import { useSesion, type Vista } from '../estado/sesion'
import { VistaAtlas } from '../vistas/Atlas'
import { VistaCronologia } from '../vistas/Cronologia'
import { VistaEvaluacion } from '../vistas/Evaluacion'
import { VistaGenesis } from '../vistas/Genesis'
import { VistaGrafo } from '../vistas/Grafo'
import { VistaHistorial } from '../vistas/Historial'
import { VistaLeyes } from '../vistas/Leyes'
import { VistaOntologia } from '../vistas/Ontologia'
import { VistaSalud } from '../vistas/Salud'
import { HojaDeCambios } from './HojaDeCambios'
import { VISTAS } from './Paleta'

const COMPONENTE: Record<Vista, () => React.JSX.Element> = {
  grafo: VistaGrafo,
  cronologia: VistaCronologia,
  atlas: VistaAtlas,
  historial: VistaHistorial,
  genesis: VistaGenesis,
  salud: VistaSalud,
  leyes: VistaLeyes,
  ontologia: VistaOntologia,
  evaluacion: VistaEvaluacion,
}

export function Lienzo() {
  const vista = useSesion((s) => s.vista)
  const ver = useSesion((s) => s.verVista)
  const mundoId = useSesion((s) => s.mundoId)
  const pendiente = useConversacion((s) => s.interrupt)
  const hojaAbierta = useConversacion((s) => s.hojaAbierta)
  const abrirHoja = useConversacion((s) => s.abrirHoja)
  const visibles = mundoId ? VISTAS : VISTAS.filter((v) => v.id === 'genesis' || v.id === 'evaluacion')
  const actual = visibles.some((v) => v.id === vista) ? vista : 'genesis'
  const V = COMPONENTE[actual]
  return (
    <Tabs.Root value={actual} onValueChange={(v) => ver(v as Vista)} className="relative flex h-full min-h-0 flex-col" activationMode="manual">
      <div className="flex items-center gap-2 border-b border-linea bg-prusia px-2">
        <Tabs.List aria-label="Vistas del lienzo" className="flex min-w-0 flex-1 gap-0.5 overflow-x-auto">
          {visibles.map((v) => (
            <Tabs.Trigger
              key={v.id}
              value={v.id}
              className="relative whitespace-nowrap px-2.5 py-2 text-xs text-cian transition-colors duration-150 hover:text-tiza data-[state=active]:text-tiza data-[state=active]:after:absolute data-[state=active]:after:inset-x-2 data-[state=active]:after:bottom-0 data-[state=active]:after:h-0.5 data-[state=active]:after:bg-tiza"
            >
              {v.nombre}
            </Tabs.Trigger>
          ))}
        </Tabs.List>
        {pendiente && !hojaAbierta && (
          <button type="button" className="boton boton-decision my-1 shrink-0 !py-1 text-xs" onClick={() => abrirHoja(true)}>
            Propuesta pendiente
          </button>
        )}
      </div>
      <Tabs.Content value={actual} className="relative min-h-0 flex-1 outline-none" tabIndex={-1}>
        <V />
      </Tabs.Content>
      <HojaDeCambios />
    </Tabs.Root>
  )
}
