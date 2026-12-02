import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Every chunk indexed from a source: its text, the text that was embedded and its stored properties.
export function useSourceChunks(id, enabled = true) {
  return useQuery({
    queryKey: queryKeys.sourceChunks(id),
    queryFn: () => api.get(endpoints.sourceChunks(id)),
    enabled: Boolean(id) && enabled,
    staleTime: 60 * 1000,
  })
}
