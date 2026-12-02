import Icon from './Icon'

// Stays until it is clicked or dismissed, so someone who was away still sees that the analysis finished.
function CompletionToast({ item, onOpen, onClose }) {
  const open = () => onOpen(item.id)
  return <div className={`done-toast ${item.failed ? 'failed' : ''}`} role="alert" tabIndex={0} onClick={open} onKeyDown={e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), open())}>
    <span className="done-toast-icon"><Icon name={item.failed ? 'alert' : 'circleCheck'} size={18}/></span>
    <div className="done-toast-text">
      <b>{item.failed ? 'Analysis failed' : 'Regulation analysed'}</b>
      <span title={item.name}>{item.name}</span>
      <small>{item.failed
        ? item.error || 'Processing stopped before the analysis finished.'
        : `${item.obligations} obligation${item.obligations === 1 ? '' : 's'} extracted · ${item.gaps} open gap${item.gaps === 1 ? '' : 's'} sent for review`}</small>
      <em>{item.failed ? 'Open to retry' : 'View regulation'} <Icon name="arrow" size={12}/></em>
    </div>
    <span className="done-toast-close" role="button" tabIndex={0} aria-label="Dismiss" onClick={e => { e.stopPropagation(); onClose(item.id) }} onKeyDown={e => { if (e.key === 'Enter') { e.stopPropagation(); onClose(item.id) } }}><Icon name="close" size={13}/></span>
  </div>
}

// Pop-ups for regulations whose analysis finished, shown on whatever page is open. Clicking one opens it.
export default function CompletionToasts({ items, onOpen, onClose, shifted = false }) {
  if (!items.length) return null
  return <div className={`done-toasts ${shifted ? 'shifted' : ''}`} aria-live="assertive">
    {items.map(item => <CompletionToast key={item.id} item={item} onOpen={onOpen} onClose={onClose}/>)}
  </div>
}
