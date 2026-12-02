import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// Obligations extracted from one circular, optionally only those that apply (or do not apply) to the company.
export function useObligations(id, applicable) {
  return useQuery({
    queryKey: [...queryKeys.circularObligations(id), applicable ?? 'all'],
    queryFn: () => api.get(endpoints.circularObligations(id), { applicable }),
    enabled: id != null,
  })
}
