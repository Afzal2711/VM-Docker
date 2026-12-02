import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { invalidateAll } from './invalidate'

// Removes a circular with its obligations, findings and actions. The audit trail keeps the record.
export function useDeleteCircular() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id }) => api.del(endpoints.circular(id)),
    onSuccess: () => invalidateAll(queryClient),
  })
}
