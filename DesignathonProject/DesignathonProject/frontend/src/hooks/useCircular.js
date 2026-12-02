import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { toCircular } from '../api/mappers/circular'

export function useCircular(id) {
  return useQuery({
    queryKey: queryKeys.circular(id),
    queryFn: () => api.get(endpoints.circular(id)),
    select: toCircular,
    enabled: id != null,
  })
}
