import { useCallback, useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { queryKeys } from '../api/queryKeys'
import { toCircular } from '../api/mappers/circular'
import { useCirculars } from './useCirculars'

// Regulations whose processing finished while the app was open, wherever the person is: each one was seen
// processing in the regulations list (or was just uploaded, `watching`) and then seen finished. Keeping the list
// query mounted here makes it poll while anything is processing, on every page.
export function useFinishedAnalyses(enabled, watching, onFinished) {
  const queryClient = useQueryClient()
  const [finished, setFinished] = useState([])
  const watched = useRef(watching)
  useEffect(() => { watched.current = watching }, [watching])
  useCirculars({ enabled })

  useEffect(() => {
    if (!enabled) return undefined
    let processing = null
    const check = () => {
      const raw = queryClient.getQueryData(queryKeys.circulars)
      if (!raw) return
      const list = raw.map(toCircular)
      const now = new Set(list.filter(c => c.processing).map(c => c.id))
      const before = new Set([...(processing || []), ...watched.current])
      const done = list.filter(c => before.has(c.id) && !now.has(c.id))
      processing = now
      if (!done.length) return
      setFinished(all => [
        ...all.filter(item => !done.some(c => c.id === item.id)),
        ...done.map(c => ({ id: c.id, name: c.title, failed: c.failed, error: c.error, obligations: c.obligations, gaps: c.gaps })),
      ])
      onFinished?.(done.map(c => c.id))
    }
    check()
    return queryClient.getQueryCache().subscribe(event => {
      if (event.type === 'updated' && event.query.queryKey.length === 1 && event.query.queryKey[0] === queryKeys.circulars[0]) check()
    })
  }, [enabled, queryClient, onFinished])

  const dismiss = useCallback(id => setFinished(all => all.filter(item => item.id !== id)), [])
  const clear = useCallback(() => setFinished([]), [])
  return { finished, dismiss, clear }
}
