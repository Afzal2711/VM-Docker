import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toFinding } from '../api/mappers/finding'

const REVIEW_SYNC_INTERVAL_MS = 5000

// Assessed, applicable obligations for the compliance review queue.
export function useFindings({ enabled = true } = {}) {
  return useQuery({
    queryKey: queryKeys.findings,
    queryFn: () => api.get(endpoints.findings()),
    select: list => list.map(toFinding),
    enabled,
    refetchInterval: REVIEW_SYNC_INTERVAL_MS,
  })
}
