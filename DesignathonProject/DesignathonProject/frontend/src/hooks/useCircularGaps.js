import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Every obligation of one circular with its gap assessment and the company-graph matches behind it.
export function useCircularGaps(id) {
  return useQuery({
    queryKey: queryKeys.circularGaps(id),
    queryFn: () => api.get(endpoints.circularGaps(id)),
    enabled: id != null,
  })
}
