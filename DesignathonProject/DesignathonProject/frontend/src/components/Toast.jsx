import Icon from './Icon'

export default function Toast({ toast, onClose }) {
  if (!toast) return null
  return <div className={`toast ${toast.tone}`} role="status" key={toast.id}>
    <Icon name={toast.tone === 'error' ? 'alert' : 'circleCheck'} size={16}/>
    <span>{toast.message}</span>
    <button onClick={onClose} aria-label="Dismiss"><Icon name="close" size={13}/></button>
  </div>
}
