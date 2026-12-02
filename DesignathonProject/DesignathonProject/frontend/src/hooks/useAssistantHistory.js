import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// The signed-in person's earlier questions and answers, newest first.
export function useAssistantHistory({ limit = 20, enabled = true } = {}) {
  return useQuery({
    queryKey: [...queryKeys.assistantHistory, limit],
    queryFn: () => api.get(endpoints.assistantHistory(), { limit }),
    enabled,
  })
}
