import { trazosGlifo } from '../lib/glifos'

/** Glifo del tipo raíz, teñido con el color del tipo. */
export function Glifo({ raiz, color, tamano = 14, titulo }: { raiz: string; color?: string; tamano?: number; titulo?: string }) {
  return (
    <svg
      width={tamano}
      height={tamano}
      viewBox="0 0 24 24"
      fill="none"
      stroke={color ?? 'currentColor'}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      role={titulo ? 'img' : undefined}
      aria-hidden={titulo ? undefined : true}
      aria-label={titulo}
      className="shrink-0"
      dangerouslySetInnerHTML={{ __html: trazosGlifo(raiz) }}
    />
  )
}

/** Etiqueta de tipo con glifo y color derivados de la ontología. */
export function EtiquetaTipo({ tipo, raiz, color }: { tipo: string; raiz: string; color: string }) {
  return (
    <span className="inline-flex items-center gap-1 text-2xs mono" style={{ color }}>
      <Glifo raiz={raiz} color={color} tamano={12} />
      {tipo}
    </span>
  )
}
