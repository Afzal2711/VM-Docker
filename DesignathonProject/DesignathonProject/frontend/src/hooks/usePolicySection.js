import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

export function usePolicySection(actionCode, sectionId) {
  return useQuery({
    queryKey: ['actions', actionCode, 'policy-sections', sectionId],
    queryFn: () => api.get(endpoints.actionPolicySection(actionCode, sectionId)),
    enabled: Boolean(actionCode && sectionId),
  })
}
