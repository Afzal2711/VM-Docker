import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'

// The original company document as a browser URL that an embedded viewer can open. The file is fetched with the
// signed-in session, so a plain link would be refused. The URL is made once per document and kept for the whole
// visit (there are only a handful of sources), so reopening the viewer is instant.
export function useSourceFile(id, fallbackName) {
  const query = useQuery({
    queryKey: queryKeys.sourceFile(id),
    queryFn: async () => {
      const { blob } = await api.download(endpoints.sourceFile(id), fallbackName)
      return URL.createObjectURL(blob)
    },
    enabled: Boolean(id),
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  })
  return { ...query, url: query.data || null }
}
