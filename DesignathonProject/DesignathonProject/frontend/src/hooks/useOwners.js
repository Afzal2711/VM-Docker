import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toOwner } from '../api/mappers/owner'

// The responsible owners stored in the database: the people actions can be assigned to.
export function useOwners({ enabled = true } = {}) {
  return useQuery({
    queryKey: queryKeys.owners,
    queryFn: () => api.get(endpoints.owners()),
    select: list => list.map(toOwner),
    staleTime: 5 * 60 * 1000,
    enabled,
  })
}
