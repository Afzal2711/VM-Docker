import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { invalidateAll } from './invalidate'

// Runs the whole pipeline again for a circular, from reading the PDF to drafting the action plan.
export function useReprocessCircular() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: id => api.post(endpoints.circularReprocess(id)),
    onSuccess: () => invalidateAll(queryClient),
  })
}
