import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toAction } from '../api/mappers/action'

const ACTION_SYNC_INTERVAL_MS = 5000

// Approved remediation work. The server limits action-owner accounts to work assigned to their responsible owner.
export function useActions({ enabled = true } = {}) {
  return useQuery({
    queryKey: queryKeys.actions,
    queryFn: () => api.get(endpoints.actions()),
    select: list => list.map(toAction).filter(a => a.approved && a.stage !== 'cancelled'),
    refetchInterval: ACTION_SYNC_INTERVAL_MS,
    enabled,
  })
}
