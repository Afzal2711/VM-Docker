import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// The company documents behind the knowledge graph, with how much of each was indexed.
export function useSources(enabled = true) {
  return useQuery({
    queryKey: queryKeys.sources,
    queryFn: () => api.get(endpoints.sources()),
    enabled,
    staleTime: 60 * 1000,
  })
}
