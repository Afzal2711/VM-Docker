import Icon from './Icon'

// Shown in place of page content while its queries load or after they fail.
// Pass every query the page needs; renders nothing once they all have data.
export default function LoadState({ queries, label = 'Loading…' }) {
  const failed = queries.find(q => q.isError)
  if (failed) {
    return <div className="empty load-state" role="alert">
      <span className="icon-box"><Icon name="alert"/></span>
      <b>Couldn’t load this page</b>
      <p>{failed.error?.message || 'The server returned an error.'}</p>
      <button className="secondary" onClick={() => queries.forEach(q => q.refetch())}><Icon name="refresh" size={14}/> Try again</button>
    </div>
  }
  if (queries.some(q => q.isPending)) {
    return <div className="empty load-state" aria-busy="true"><span className="spinner" aria-hidden/><p>{label}</p></div>
  }
  return null
}
