import { useEffect } from 'react'

// Runs `handler` when the Escape key is pressed while the component is mounted.
export function useEscape(handler) {
  useEffect(() => {
    const onKey = e => { if (e.key === 'Escape') handler() }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [handler])
}

// Runs `handler` when the user presses outside of the element held by `ref`.
export function useOutsideClick(ref, handler, active = true) {
  useEffect(() => {
    if (!active) return undefined
    const onDown = e => { if (ref.current && !ref.current.contains(e.target)) handler() }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [ref, handler, active])
}

export const initialsOf = name => name.split(' ').filter(Boolean).map(part => part[0]).join('').slice(0, 2).toUpperCase()

export const formatSize = bytes => bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`
