import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

export function useViewActionRegulationSource() {
  const mutation = useMutation({
    mutationFn: async ({ actionCode, page, fileName }) => {
      const { blob } = await api.download(endpoints.actionRegulationSourceDocument(actionCode), fileName)
      return {
        url: URL.createObjectURL(blob),
        page,
        fileName,
        title: 'Original regulation',
        kind: 'regulation',
      }
    },
  })

  return { view: mutation.mutate, isPending: mutation.isPending }
}
