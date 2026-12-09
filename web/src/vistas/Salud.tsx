// Salud del canon: hallazgos abiertos y huecos, cada uno con «llevar a Walker».
import { useHallazgos, useMundo } from '../api/consultas'
import type { Hueco } from '../api/tipos'
import { ChipCita } from '../componentes/ChipCita'
import { TarjetaHallazgo } from '../componentes/HojaDeCambios'
import { useSesion } from '../estado/sesion'
import { formatearAnio } from '../lib/calendario'

function llevarAWalker(texto: string) {
  const s = useSesion.getState()
  s.fijarBorrador(texto)
  if (window.matchMedia('(max-width: 1023px)').matches) s.abrirCajon('conversacion')
  setTimeout(() => document.getElementById('entrada-chat')?.focus(), 50)
}

const NOMBRE_HUECO: Record<Hueco['tipo'], string> = {
  sin_motivacion: 'Sin motivación',
  evento_sin_causa: 'Evento sin causa',
  vacio_temporal: 'Vacío temporal',
  aislada: 'Entidad aislada',
}

export function VistaSalud() {
  const { data, isLoading, isError, refetch } = useHallazgos()
  const { data: mundo } = useMundo()
  const fijarAnio = useSesion((s) => s.fijarAnio)
  if (isLoading) return <p className="p-6 text-sm text-cian">Revisando el canon…</p>
  if (isError || !data)
    return (
      <p className="p-6 text-sm text-tiza">
        No pude cargar los hallazgos.{' '}
        <button type="button" className="boton" onClick={() => refetch()}>
          Reintentar
        </button>
      </p>
    )
  const errores = data.hallazgos.filter((h) => h.severidad === 'error').length
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto grid max-w-5xl gap-6 p-6 lg:grid-cols-2">
        <section>
          <h3 className="rotulo mb-2">
            Hallazgos · {data.hallazgos.length} {errores > 0 && `(${errores} errores)`}
          </h3>
          {data.hallazgos.length === 0 && <p className="lore text-cian">Ninguna contradicción abierta. El canon está sano.</p>}
          <ul className="flex flex-col gap-3">
            {data.hallazgos.map((h, i) => (
              <li key={i} className="list-none">
                <ul>
                  <TarjetaHallazgo h={h} />
                </ul>
                <button type="button" className="boton boton-fantasma mt-1 text-xs" onClick={() => llevarAWalker(`Resuelve este hallazgo: ${h.descripcion}`)}>
                  Llevar a Walker →
                </button>
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h3 className="rotulo mb-2">Huecos · {data.huecos.length}</h3>
          {data.huecos.length === 0 && <p className="lore text-cian">No hay huecos detectados.</p>}
          <ul className="flex flex-col gap-2">
            {data.huecos.map((h, i) => (
              <li key={i} className="rounded-plano border-l-2 border-cian bg-hondo px-3 py-2 text-sm">
                <p className="rotulo">{NOMBRE_HUECO[h.tipo] ?? h.tipo}</p>
                <p className="mt-1 text-tiza">{h.descripcion}</p>
                <div className="mt-1.5 flex flex-wrap items-center gap-1">
                  {h.afecta.map((id) => (
                    <ChipCita key={id} cita={{ tipo: 'E', id }} />
                  ))}
                  {h.desde !== undefined && (
                    <button type="button" className="boton boton-fantasma mono !py-0.5 text-2xs" onClick={() => fijarAnio(h.desde!)}>
                      {formatearAnio(h.desde, mundo?.calendario)}
                      {h.hasta !== undefined && ` – ${formatearAnio(h.hasta, mundo?.calendario)}`}
                    </button>
                  )}
                  <button type="button" className="boton boton-fantasma ml-auto text-xs" onClick={() => llevarAWalker(`Propón cómo llenar este hueco: ${h.descripcion}`)}>
                    Llevar a Walker →
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  )
}
