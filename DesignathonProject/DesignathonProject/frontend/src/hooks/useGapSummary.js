import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Coverage counts for one circular: obligations, applicable, assessed, covered, partially covered, not covered.
export function useGapSummary(id) {
  return useQuery({
    queryKey: queryKeys.circularGapSummary(id),
    queryFn: () => api.get(endpoints.circularGapSummary(id)),
    enabled: id != null,
  })
}
