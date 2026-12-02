import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

export function useActionObligations(actionCode) {
  return useQuery({
    queryKey: ['actions', actionCode, 'obligations'],
    queryFn: () => api.get(endpoints.actionObligations(actionCode)),
    enabled: Boolean(actionCode),
  })
}
