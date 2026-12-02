import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toAuditRow } from '../api/mappers/audit'

export function useAuditLog({ limit = 200, circularId, enabled = true } = {}) {
  return useQuery({
    queryKey: [...queryKeys.audit, limit, circularId ?? 'all'],
    queryFn: () => api.get(endpoints.audit(), { limit, circular_id: circularId }),
    select: list => list.map(toAuditRow),
    enabled,
  })
}
