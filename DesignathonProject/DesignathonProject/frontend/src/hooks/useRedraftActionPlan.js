import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { invalidateAll } from './invalidate'

// Drafts the action plan of a circular again from its current gap assessments.
export function useRedraftActionPlan() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: id => api.post(endpoints.circularActionPlan(id)),
    onSuccess: () => invalidateAll(queryClient),
  })
}
