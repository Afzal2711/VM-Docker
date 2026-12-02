import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// The graph's node labels and relationship types (Neo4j's db.schema.visualization), with counts.
export function useGraphSchema(enabled = true) {
  return useQuery({
    queryKey: queryKeys.graphSchema,
    queryFn: () => api.get(endpoints.graphSchema()),
    enabled,
    staleTime: 60 * 1000,
  })
}
