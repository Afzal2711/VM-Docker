import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

function saveBlob(blob, fileName) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  link.click()
  URL.revokeObjectURL(url)
}

// Downloads the full JSON export of a circular: obligations, gap analysis and action plan.
export function useExportCircular() {
  return useMutation({
    mutationFn: async ({ id, fileName }) => {
      const { blob, fileName: served } = await api.download(endpoints.circularExport(id), fileName || `circular-${id}.json`)
      saveBlob(blob, served)
    },
  })
}
