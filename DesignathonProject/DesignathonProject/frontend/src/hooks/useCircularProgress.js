import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { openCircularSocket } from '../api/ws'
import { invalidateAll } from './invalidate'

const IDLE = { events: [], latest: null, connected: false, finished: false, error: null }

// Live processing progress of one circular over the backend WebSocket. The server replays stored
// events first, streams new ones, and closes the socket when processing has ended.
export function useCircularProgress(circularId) {
  const queryClient = useQueryClient()
  const [progress, setProgress] = useState({ id: null, ...IDLE })

  useEffect(() => {
    if (circularId == null) return undefined
    const socket = openCircularSocket(circularId)
    const update = change => setProgress(state => ({ ...(state.id === circularId ? state : IDLE), id: circularId, ...change(state) }))

    socket.onopen = () => update(() => ({ connected: true }))
    socket.onmessage = message => {
      const event = JSON.parse(message.data)
      update(state => ({ events: [...(state.id === circularId ? state.events : []), event], latest: event }))
    }
    socket.onerror = () => update(() => ({ error: 'Live progress updates were interrupted.' }))
    socket.onclose = () => {
      update(() => ({ connected: false, finished: true }))
      invalidateAll(queryClient)
    }
    return () => {
      socket.onclose = null
      socket.close()
    }
  }, [circularId, queryClient])

  const current = progress.id === circularId ? progress : IDLE
  return {
    ...current,
    stage: current.latest?.stage || 'queued',
    message: current.latest?.message || 'Waiting for the server…',
    percent: Math.round((current.latest?.progress ?? 0) * 100),
    failed: current.latest?.stage === 'failed',
  }
}
