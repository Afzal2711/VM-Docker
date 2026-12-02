import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

export function useViewPolicySource() {
  const mutation = useMutation({
    mutationFn: async ({ actionCode, sectionId }) => {
      const section = await api.get(endpoints.actionPolicySection(actionCode, sectionId))
      const { blob } = await api.download(endpoints.actionPolicySectionSource(actionCode, sectionId), 'handbook.pdf')
      return {
        url: URL.createObjectURL(blob),
        page: section.page,
        fileName: 'Arthveda Securities Policy Handbook.pdf',
        title: section.breadcrumb || section.title || sectionId,
        kind: 'handbook',
      }
    },
  })

  return { view: mutation.mutate, isPending: mutation.isPending }
}
