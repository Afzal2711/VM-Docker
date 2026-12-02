import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

export const EXPLORE_LIMIT = 1000

// Every node of the knowledge graph (without embeddings) and the relationships among them.
export function useGraphExplore(enabled = true) {
  return useQuery({
    queryKey: queryKeys.graphExplore(EXPLORE_LIMIT),
    queryFn: () => api.get(endpoints.graphExplore(EXPLORE_LIMIT)),
    enabled,
    staleTime: 60 * 1000,
  })
}
