import { useQuery } from '@tanstack/react-query'
import { ApiError, api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toAction } from '../api/mappers/action'

// The drafted action plan of one circular, or null when none has been drafted yet.
export function useActionPlan(id) {
  return useQuery({
    queryKey: queryKeys.circularActionPlan(id),
    queryFn: async () => {
      try {
        return await api.get(endpoints.circularActionPlan(id))
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null
        throw error
      }
    },
    select: plan => (plan ? { ...plan, items: plan.items.map(toAction) } : null),
    enabled: id != null,
  })
}
