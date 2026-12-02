import Icon from './Icon'

export default function Metric({ label, value, note, icon, tone, onClick }) {
  const clickable = typeof onClick === 'function'
  return <section
    className={`metric ${clickable ? 'clickable' : ''}`}
    onClick={onClick}
    onKeyDown={clickable ? e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onClick()) : undefined}
    role={clickable ? 'button' : undefined}
    tabIndex={clickable ? 0 : undefined}
  ><div className={`metric-icon ${tone}`}><Icon name={icon}/></div><span>{label}</span><b>{value}</b><small className={tone === 'red' ? 'negative' : ''}>{note}</small></section>
}
