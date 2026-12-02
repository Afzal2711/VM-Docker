import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// One graph node with its properties and every directly connected node.
export function useGraphNode(id) {
  return useQuery({
    queryKey: queryKeys.graphNode(id),
    queryFn: () => api.get(endpoints.graphNode(id)),
    enabled: Boolean(id),
    staleTime: 60 * 1000,
  })
}
