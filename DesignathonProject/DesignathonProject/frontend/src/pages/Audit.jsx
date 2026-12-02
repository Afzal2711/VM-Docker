import { useState } from 'react'
import Icon from '../components/Icon'
import Badge from '../components/Badge'
import Topbar from '../components/Topbar'
import LoadState from '../components/LoadState'
import { useAuditLog } from '../hooks/useAuditLog'
import { downloadCsv } from '../utils/downloadCsv'

export default function Audit() {
  const auditQuery = useAuditLog({ limit: 500 })
  const rows = auditQuery.data || []
  const [query, setQuery] = useState('')
  const [actor, setActor] = useState('All')
  const actors = [...new Set(rows.map(r => r.person))]
  const shown = rows.filter(r => (actor === 'All' || r.person === actor) && `${r.action} ${r.target} ${r.person} ${r.detail}`.toLowerCase().includes(query.toLowerCase()))
  return <>
    <Topbar title="Audit trail" subtitle="A complete, append-only record of compliance activity." action={<button className="secondary" onClick={() => downloadCsv('aegis-audit-log.csv', [['Time', 'Actor', 'Action', 'Entity', 'Detail'], ...shown.map(r => [r.timestamp, r.person, r.action, r.target, r.detail])])}><Icon name="download" size={16}/> Export log</button>}/>
    <div className="page-content">
      <div className="audit-banner"><Icon name="lock"/><div><b>Audit integrity protected</b><p>Events are append-only and stored on the server. Every upload, AI analysis, review decision and action change is recorded with who did it and when.</p></div><Badge tone="success">Server-side</Badge></div>
      <div className="toolbar"><div className="search-box"><Icon name="search" size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search activity, entity, or user..."/></div><div className="select-button"><Icon name="users" size={16}/><select value={actor} onChange={e => setActor(e.target.value)} aria-label="Filter by actor"><option value="All">All actors</option>{actors.map(a => <option key={a}>{a}</option>)}</select></div><Badge tone="info"><Icon name="lock" size={12}/> Append-only ledger</Badge><span className="result-count">{shown.length} event{shown.length === 1 ? '' : 's'}</span></div>
      {auditQuery.data ? <section className="panel audit-list"><div className="audit-date">ACTIVITY LOG</div>
        {shown.map(r => <div className="audit-row" key={r.id}><div className="audit-rail"><span className={`avatar ${r.initials === 'AI' ? 'purple' : ''}`}>{r.initials}</span><i/></div><div><b>{r.action}</b><p>{r.target}</p><small>{r.detail}</small></div><div className="audit-who"><b>{r.person}</b><span>{r.time}</span></div><Badge tone="success">Recorded</Badge></div>)}
        {!shown.length && <div className="empty"><span className="icon-box"><Icon name="search"/></span><b>{rows.length ? 'No matching events' : 'No activity yet'}</b><p>{rows.length ? 'Try a different search or actor filter.' : 'Uploads, reviews and action updates will be listed here.'}</p></div>}
      </section> : <LoadState queries={[auditQuery]} label="Loading the audit trail…"/>}
    </div>
  </>
}
