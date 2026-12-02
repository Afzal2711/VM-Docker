export default function Setting({ label, detail, on, onChange }) {
  return <div className="setting-row"><div><b>{label}</b><p>{detail}</p></div><button className={`toggle ${on ? 'on' : ''}`} onClick={() => onChange(!on)} role="switch" aria-checked={on} aria-label={label}><i/></button></div>
}
