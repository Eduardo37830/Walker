// Colores por tipo de entidad derivados de la ontología del mundo (WALKER.md §14.3):
// misma luminosidad y croma en OKLCH, tonos repartidos. Ningún color de tipo va fijo en código.
import type { TipoEntidad } from '../api/tipos'

const L = 0.8
const C = 0.1
// Se reservan los tonos del carmín (~15°) y del ocre (~78°): un tipo nunca debe parecer
// «error» ni «pendiente de decisión». Los tonos de tipo viven en el arco restante.
const ARCO_INICIO = 105
const ARCO_FIN = 345

export function oklchAHex(l: number, c: number, hGrados: number): string {
  const h = (hGrados * Math.PI) / 180
  const a = c * Math.cos(h)
  const b = c * Math.sin(h)
  const l_ = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3
  const m_ = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3
  const s_ = (l - 0.0894841775 * a - 1.291485548 * b) ** 3
  const lin = [
    4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
    -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
    -0.0041960863 * l_ - 0.7034186147 * m_ + 1.707614701 * s_,
  ]
  return (
    '#' +
    lin
      .map((x) => {
        const v = x <= 0.0031308 ? 12.92 * x : 1.055 * Math.max(x, 0) ** (1 / 2.4) - 0.055
        return Math.round(Math.min(1, Math.max(0, v)) * 255)
          .toString(16)
          .padStart(2, '0')
      })
      .join('')
  )
}

/** Ordena tipos agrupando cada raíz con sus subtipos (así los parientes tienen tonos vecinos). */
export function ordenarTipos(tipos: TipoEntidad[]): TipoEntidad[] {
  const hijos = new Map<string | null, TipoEntidad[]>()
  for (const t of tipos) {
    const p = t.padre && tipos.some((x) => x.id === t.padre) ? t.padre : null
    hijos.set(p, [...(hijos.get(p) ?? []), t])
  }
  const r: TipoEntidad[] = []
  const visitar = (t: TipoEntidad) => {
    r.push(t)
    for (const h of hijos.get(t.id) ?? []) visitar(h)
  }
  for (const raiz of hijos.get(null) ?? []) visitar(raiz)
  return r
}

export interface Paleta {
  color: (tipo: string) => string
  /** Tono en grados (para mezclas en CSS). */
  tono: (tipo: string) => number
}

export function paletaDeTipos(tipos: TipoEntidad[] | undefined): Paleta {
  const orden = ordenarTipos(tipos ?? [])
  const n = Math.max(orden.length, 1)
  const tonos = new Map<string, number>()
  orden.forEach((t, i) => tonos.set(t.id, ARCO_INICIO + ((i + 0.5) * (ARCO_FIN - ARCO_INICIO)) / n))
  const cache = new Map<string, string>()
  const tono = (tipo: string) => {
    const t = tonos.get(tipo)
    if (t !== undefined) return t
    // Tipo desconocido (aún no en la ontología cargada): tono estable por hash.
    let h = 0
    for (const ch of tipo) h = (h * 31 + ch.charCodeAt(0)) >>> 0
    return ARCO_INICIO + (h % (ARCO_FIN - ARCO_INICIO))
  }
  return {
    tono,
    color: (tipo) => {
      let c = cache.get(tipo)
      if (!c) {
        c = oklchAHex(L, C, tono(tipo))
        cache.set(tipo, c)
      }
      return c
    },
  }
}
