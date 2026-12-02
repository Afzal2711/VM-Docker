import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Loads the extracted company graph into the graph store again and recomputes its embeddings.
export function useSyncGraph() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api.post(endpoints.graphIngest(), undefined, { embed: true }),
    onSuccess: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.graphSummary }),
      queryClient.invalidateQueries({ queryKey: queryKeys.graph }),
      queryClient.invalidateQueries({ queryKey: queryKeys.sources }),
      queryClient.invalidateQueries({ queryKey: queryKeys.owners }),
    ]),
  })
}
