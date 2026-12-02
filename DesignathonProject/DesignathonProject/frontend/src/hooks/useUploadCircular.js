import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { toCircular } from '../api/mappers/circular'
import { invalidateAll } from './invalidate'

// Uploads a circular PDF. Resolves with the circular and whether the same file was already analysed
// (the backend answers 200 for a duplicate and 202 when new processing started).
export function useUploadCircular() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ file, force = false }) => {
      const form = new FormData()
      form.append('file', file)
      const { body } = await api.upload(endpoints.circulars(), form, { force: force || undefined })
      return { circular: toCircular(body.circular), duplicate: body.duplicate }
    },
    onSuccess: () => invalidateAll(queryClient),
  })
}
