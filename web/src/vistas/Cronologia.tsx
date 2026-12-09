// Cronología: el cronoscopio a pantalla completa, con carriles por escala y cadenas causales.
import { Cronoscopio } from '../componentes/Cronoscopio'

export function VistaCronologia() {
  return (
    <div className="h-full p-3 pt-6">
      <Cronoscopio modo="completo" />
    </div>
  )
}
