import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { FINISHED_STAGES, toCircular } from '../api/mappers/circular'

const POLL_WHILE_PROCESSING_MS = 4000

// Every uploaded circular, newest first. Polls while any of them is still being processed.
export function useCirculars({ enabled = true } = {}) {
  return useQuery({
    enabled,
    queryKey: queryKeys.circulars,
    queryFn: () => api.get(endpoints.circulars()),
    select: list => list.map(toCircular),
    refetchInterval: query => (
      (query.state.data || []).some(c => !FINISHED_STAGES.includes(c.status)) ? POLL_WHILE_PROCESSING_MS : false
    ),
  })
}
