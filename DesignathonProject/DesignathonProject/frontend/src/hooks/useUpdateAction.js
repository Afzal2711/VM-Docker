import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { invalidateAll } from './invalidate'

// Changes an action's status, owner, target date or wording. Only the fields given are sent.
export function useUpdateAction() {
  const queryClient = useQueryClient()
  return useMutation({
    // The server records the change under the signed-in person's name.
    mutationFn: ({ code, status, ownerId, dueDate, title, description, comment }) => {
      const body = { status, owner_id: ownerId, due_date: dueDate, title, description, comment }
      Object.keys(body).forEach(key => { if (body[key] === undefined) delete body[key] })
      return api.patch(endpoints.action(code), body)
    },
    onSuccess: () => invalidateAll(queryClient, [queryKeys.actions, queryKeys.findings, queryKeys.audit]),
  })
}
