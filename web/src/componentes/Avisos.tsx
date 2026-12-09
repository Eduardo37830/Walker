// Avisos (toasts) con «Deshacer», diálogo de confirmación y región aria-live global.
import * as AlertDialog from '@radix-ui/react-alert-dialog'
import { useEffect, useState } from 'react'
import { pedirRestaurar, useConfirmar } from '../estado/acciones'
import { useAvisos, type Aviso } from '../estado/avisos'

function Tostada({ a }: { a: Aviso }) {
  const cerrar = useAvisos((s) => s.cerrar)
  useEffect(() => {
    const t = setTimeout(() => cerrar(a.id), a.duracion ?? (a.tono === 'error' ? 10_000 : 6_000))
    return () => clearTimeout(t)
  }, [a, cerrar])
  return (
    <li
      className={`aparecer pointer-events-auto flex items-center gap-3 rounded-plano bg-abismo px-3 py-2 text-sm text-tiza shadow-xl ${
        a.tono === 'error' ? 'border-l-2 border-carmin' : 'border-l-2 border-cian'
      }`}
    >
      <span className="min-w-0 flex-1">{a.texto}</span>
      {a.deshacer && (
        <button
          type="button"
          className="boton"
          onClick={() => {
            pedirRestaurar(a.deshacer!.snapshotId, a.deshacer!.nombre)
            cerrar(a.id)
          }}
        >
          Deshacer
        </button>
      )}
      <button type="button" className="boton boton-fantasma !px-1.5" aria-label="Cerrar aviso" onClick={() => cerrar(a.id)}>
        ✕
      </button>
    </li>
  )
}

export function Avisos() {
  const avisos = useAvisos((s) => s.avisos)
  const anuncio = useAvisos((s) => s.anuncio)
  return (
    <>
      <div className="solo-lector" aria-live="polite" aria-atomic="true">
        {anuncio}
      </div>
      <ol className="pointer-events-none fixed bottom-[calc(var(--crono-alto)+0.75rem)] left-1/2 z-50 flex w-[min(40rem,calc(100%-2rem))] -translate-x-1/2 flex-col gap-2" aria-label="Avisos">
        {avisos.map((a) => (
          <Tostada key={a.id} a={a} />
        ))}
      </ol>
      <DialogoConfirmar />
    </>
  )
}

function DialogoConfirmar() {
  const pedido = useConfirmar((s) => s.pedido)
  const cerrar = useConfirmar((s) => s.cerrar)
  const [ocupado, setOcupado] = useState(false)
  return (
    <AlertDialog.Root open={!!pedido} onOpenChange={(o) => !o && !ocupado && cerrar()}>
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 z-50 bg-abismo/70" />
        <AlertDialog.Content className="aparecer fixed left-1/2 top-1/3 z-50 w-[min(28rem,calc(100%-2rem))] -translate-x-1/2 rounded-plano border-2 border-ocre bg-abismo p-5 text-tiza shadow-2xl">
          <AlertDialog.Title className="text-lg">{pedido?.titulo}</AlertDialog.Title>
          <AlertDialog.Description className="mt-2 text-sm text-cian">{pedido?.descripcion}</AlertDialog.Description>
          <div className="mt-5 flex justify-end gap-2">
            <AlertDialog.Cancel className="boton boton-fantasma" disabled={ocupado}>
              Cancelar
            </AlertDialog.Cancel>
            <button
              type="button"
              className="boton boton-decision"
              disabled={ocupado}
              onClick={async () => {
                if (!pedido) return
                setOcupado(true)
                try {
                  await pedido.accion()
                } finally {
                  setOcupado(false)
                  cerrar()
                }
              }}
            >
              {ocupado ? 'Restaurando…' : pedido?.boton}
            </button>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  )
}
