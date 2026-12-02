import { useState } from 'react'
import Icon from '../Icon'
import Badge from '../Badge'
import './company-handling.css'

const STANCE_LABELS = { supports: 'Supports', partially_supports: 'Partly supports', contradicts: 'Contradicts', unrelated: 'Unrelated' }
const STANCE_TONE = { supports: 'success', contradicts: 'critical' }

const keyOf = item => `${item.label}-${item.id}`

function Details({ item }) {
  return <div className="handling-details">
    {item.text && <p className="handling-text">{item.text}</p>}
    {item.facts.length > 0 && <dl className="handling-facts">{item.facts.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>}
    {item.evidence.map((entry, index) => <div className="handling-evidence" key={`${entry.property}-${index}`}>
      <Badge tone={STANCE_TONE[entry.stance] || 'warning'}>{STANCE_LABELS[entry.stance] || entry.stance}</Badge>
      <q>{entry.value}</q>
    </div>)}
  </div>
}

// One policy section, control or system: a short summary that opens to its full wording and facts.
function Item({ item, open, onToggle }) {
  return <article className={`handling-item ${open ? 'open' : ''}`}>
    <button type="button" className="handling-toggle" onClick={onToggle} aria-expanded={open}>
      <span className="map-icon"><Icon name={item.icon}/></span>
      <span className="handling-title"><small>{item.kind.toUpperCase()} · {item.id}</small><b>{item.name}</b>{item.summary && <em>{item.summary}</em>}</span>
      <Icon name="down" size={15}/>
    </button>
    {open && <Details item={item}/>}
  </article>
}

// What the company's own policies, controls and systems say about an obligation. Collapsed, each is one summary
// line; expanded, it shows the full wording, the facts held about it and the evidence quoted from it.
export default function CompanyHandling({ handling }) {
  const { items, closest } = handling
  const [open, setOpen] = useState(() => new Set())
  const shown = items.length ? items : closest
  const allOpen = shown.length > 0 && shown.every(item => open.has(keyOf(item)))

  const toggle = item => setOpen(current => {
    const next = new Set(current)
    if (next.has(keyOf(item))) next.delete(keyOf(item)); else next.add(keyOf(item))
    return next
  })
  const toggleAll = () => setOpen(allOpen ? new Set() : new Set(shown.map(keyOf)))

  return <div className="handling">
    <div className="handling-head">
      <h4>{items.length ? 'How the company handles this today' : 'Closest material that was found'}</h4>
      {shown.length > 0 && <button type="button" className="text-btn" onClick={toggleAll}>{allOpen ? 'Collapse all' : 'Expand all'}</button>}
    </div>
    {!items.length && <p className="handling-none">No policy section, control or system was found that covers this obligation.</p>}
    {shown.map(item => <Item key={keyOf(item)} item={item} open={open.has(keyOf(item))} onToggle={() => toggle(item)}/>)}
  </div>
}
