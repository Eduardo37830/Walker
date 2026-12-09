import { useLayoutEffect, useState, type RefObject } from 'react'

/** Tamaño de un elemento con ResizeObserver. */
export function useTamano(ref: RefObject<HTMLElement | null>) {
  const [t, setT] = useState({ ancho: 0, alto: 0 })
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => {
      const r = e.contentRect
      setT((p) => (p.ancho === r.width && p.alto === r.height ? p : { ancho: r.width, alto: r.height }))
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [ref])
  return t
}
