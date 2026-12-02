import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { invalidateAll } from './invalidate'

export function useSubmitAction() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ code, completionNotes, policyUpdates }) => api.post(endpoints.actionSubmission(code), {
      completion_notes: completionNotes,
      policy_updates: policyUpdates,
    }),
    onSuccess: () => invalidateAll(queryClient, [queryKeys.actions, queryKeys.audit]),
  })
}

export function useVerifyAction() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ code, decision, comment }) => api.post(endpoints.actionVerification(code), { decision, comment }),
    onSuccess: () => invalidateAll(queryClient, [queryKeys.actions, queryKeys.circulars, queryKeys.findings, queryKeys.audit]),
  })
}
