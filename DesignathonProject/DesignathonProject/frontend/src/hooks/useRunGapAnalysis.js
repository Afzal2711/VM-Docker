import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { invalidateAll } from './invalidate'

// Re-runs gap analysis and action planning for a circular, keeping its extracted obligations.
export function useRunGapAnalysis() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: id => api.post(endpoints.circularGapAnalysis(id)),
    onSuccess: () => invalidateAll(queryClient),
  })
}
