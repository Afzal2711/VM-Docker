import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Asks about approved policy or live workflow records; the backend returns verified citations or database-backed data.
export function useAskAssistant() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ question }) => api.post(endpoints.assistantAsk(), { question }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.assistantHistory }),
  })
}
