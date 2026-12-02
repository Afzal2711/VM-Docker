import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { endpoints } from '../api/endpoints'

// The clause itself, or the nearest parent clause the reader split out (5.2(a) falls back to 5.2).
export function clausePage(clauses, ref) {
  const match = clauses
    .filter(clause => ref === clause.ref || ref.startsWith(clause.ref + '(') || ref.startsWith(clause.ref + '.'))
    .sort((a, b) => b.ref.length - a.ref.length)[0]
  return match?.page_start
}

// Opens the original regulation PDF in a new browser tab, at the page of the cited clause.
// The tab has to be opened in the click itself, before any request, or the browser blocks it as a pop-up.
export function useViewSource() {
  const mutation = useMutation({
    mutationFn: async ({ circularId, clauseRef, tab }) => {
      try {
        const [{ blob }, clauses] = await Promise.all([
          api.download(endpoints.circularSource(circularId), 'regulation.pdf'),
          api.get(endpoints.circularClauses(circularId)).catch(() => []),
        ])
        const page = clauseRef ? clausePage(clauses, clauseRef) : null
        // Not revoked, so the tab can still reload the PDF.
        const url = URL.createObjectURL(blob)
        tab.location.href = page ? `${url}#page=${page}` : url
      } catch (error) {
        tab.close()
        throw error
      }
    },
  })

  const view = ({ circularId, clauseRef }, options) => {
    const tab = window.open('', '_blank')
    if (!tab) {
      options?.onError?.(new Error('Your browser blocked the new tab. Allow pop-ups for Aegis and try again.'))
      return
    }
    tab.document.title = 'Opening regulation…'
    tab.document.body.textContent = 'Opening the regulation PDF…'
    mutation.mutate({ circularId, clauseRef, tab }, options)
  }

  return { view, isPending: mutation.isPending }
}
