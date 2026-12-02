import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Node and relationship counts of the company knowledge graph in Neo4j.
export function useGraphSummary() {
  return useQuery({
    queryKey: queryKeys.graphSummary,
    queryFn: () => api.get(endpoints.graphSummary()),
    staleTime: 60 * 1000,
  })
}
