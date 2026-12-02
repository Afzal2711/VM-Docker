import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// The whole source document as text: each PDF page, or each worksheet.
export function useSourceDocument(id, enabled = true) {
  return useQuery({
    queryKey: queryKeys.sourceDocument(id),
    queryFn: () => api.get(endpoints.sourceDocument(id)),
    enabled: Boolean(id) && enabled,
    staleTime: 5 * 60 * 1000,
  })
}
