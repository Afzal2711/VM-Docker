import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

// Saves the original company document (PDF or Excel) to the computer.
export function useDownloadSource() {
  return useMutation({
    mutationFn: async ({ id, fileName }) => {
      const { blob, fileName: served } = await api.download(endpoints.sourceFile(id), fileName)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = served
      link.click()
      URL.revokeObjectURL(url)
    },
  })
}
