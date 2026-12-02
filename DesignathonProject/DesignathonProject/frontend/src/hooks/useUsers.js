import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toUser } from '../api/mappers/user'
import { invalidateAll } from './invalidate'

// Everyone with access to the workspace. Only administrators may ask for it.
export function useUsers({ enabled = true } = {}) {
  return useQuery({
    queryKey: queryKeys.users,
    queryFn: () => api.get(endpoints.users()),
    select: list => list.map(toUser),
    enabled,
  })
}

export function useInviteUser() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ email, role }) => api.post(endpoints.users(), { email, role }),
    onSuccess: () => invalidateAll(queryClient, [queryKeys.users, queryKeys.owners, queryKeys.audit]),
  })
}

// Changes a person's role or suspends or restores their access. Only the fields given are sent.
export function useUpdateUser() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, role, active }) => {
      const body = { role, is_active: active }
      Object.keys(body).forEach(key => { if (body[key] === undefined) delete body[key] })
      return api.patch(endpoints.user(id), body)
    },
    onSuccess: () => invalidateAll(queryClient, [queryKeys.users, queryKeys.owners, queryKeys.audit]),
  })
}
