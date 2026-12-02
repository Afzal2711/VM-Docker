// "2026-11-27T15:48:45+00:00" -> "27 Nov 2026"
export function sourceDate(timestamp) {
  if (!timestamp) return '—'
  return new Date(timestamp).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}
