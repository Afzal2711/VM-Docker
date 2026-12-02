import { useState } from 'react'
import Icon from '../Icon'
import Badge from '../Badge'
import { SEVERITIES } from '../../utils/findingGroups'
import { timeLeft } from '../../utils/dates'
import './finding-list.css'

const COVERAGE_TONE = { Covered: 'ok', Partial: 'warn', Gap: 'bad' }

function SeverityChips({ counts, total, value, onChange }) {
  const levels = SEVERITIES.filter(level => counts[level] > 0 || level === value || level !== 'Critical')
  return <div className="fl-chips" role="group" aria-label="Filter by criticality">
    <button type="button" className={`fl-chip ${value === null ? 'on' : ''}`} aria-pressed={value === null} onClick={() => onChange(null)}>All <span>{total}</span></button>
    {levels.map(level => <button key={level} type="button" className={`fl-chip ${level.toLowerCase()} ${value === level ? 'on' : ''}`} aria-pressed={value === level} onClick={() => onChange(value === level ? null : level)}>
      {level} <span>{counts[level]}</span>
    </button>)}
  </div>
}

function GroupSummary({ counts }) {
  const parts = SEVERITIES.filter(level => counts[level] > 0)
  return <span className="fl-mix">{parts.map(level => <i key={level} className={level.toLowerCase()} title={`${counts[level]} ${level.toLowerCase()}`}>{counts[level]} {level}</i>)}</span>
}

function FindingCard({ finding, tab, selected, onSelect }) {
  return <button type="button" className={`review-card cov-${COVERAGE_TONE[finding.coverage] || 'warn'} ${selected ? 'selected' : ''}`} onClick={() => onSelect(finding.id)}>
    <div><Badge tone={finding.severity.toLowerCase()}>{finding.severity}</Badge><span className="confidence">{finding.confidence}%</span></div>
    <b>{finding.title}</b><small>{finding.clause}</small>
    <div className="review-meta">
      {tab === 'pending'
        ? <><span><Icon name="clock" size={13}/> {timeLeft(finding.days)}</span><span>{finding.coverage}</span></>
        : <><Badge tone={finding.decision === 'Rejected' ? 'critical' : 'success'}>{finding.decision || finding.status}</Badge><span>{finding.owner}</span></>}
    </div>
  </button>
}

// The left pane of the review queue: findings grouped under the regulation they come from, most critical first.
export default function FindingList({
  tab, onTab, pendingCount, reviewedCount, query, onQuery, severity, onSeverity, counts, groups, currentId, onSelect,
}) {
  // Groups the officer opened or closed by hand; the rest open when they hold the selected finding or a filter is on.
  const [toggled, setToggled] = useState({})
  const filtering = Boolean(query.trim()) || severity !== null
  const isOpen = group => toggled[group.id] ?? (filtering || group.findings.some(f => f.id === currentId))
  const toggle = group => setToggled(all => ({ ...all, [group.id]: !isOpen(group) }))
  const total = SEVERITIES.reduce((sum, level) => sum + counts[level], 0)

  return <div className="review-list">
    <div className="fl-top">
    <div className="review-filter" role="tablist">
      <button role="tab" aria-selected={tab === 'pending'} className={tab === 'pending' ? 'active' : ''} onClick={() => onTab('pending')}>Pending <span>{pendingCount}</span></button>
      <button role="tab" aria-selected={tab === 'reviewed'} className={tab === 'reviewed' ? 'active' : ''} onClick={() => onTab('reviewed')}>Reviewed <span>{reviewedCount}</span></button>
    </div>
    <div className="mini-search"><Icon name="search" size={15}/><input placeholder="Search findings" value={query} onChange={e => onQuery(e.target.value)} aria-label="Search findings"/></div>
    <SeverityChips counts={counts} total={total} value={severity} onChange={onSeverity}/>
    </div>
    {groups.map(group => {
      const open = isOpen(group)
      return <section key={group.id} className={`fl-group ${open ? 'open' : ''}`}>
        <button type="button" className="fl-group-head" aria-expanded={open} onClick={() => toggle(group)}>
          <span className={`reg-logo ${group.regulator.toLowerCase()}`}>{group.regulator.slice(0, 2)}</span>
          <span className="fl-group-text">
            <b title={group.title}>{group.title}</b>
            <small>{group.regulator} · {group.findings.length} obligation{group.findings.length === 1 ? '' : 's'}</small>
            <GroupSummary counts={group.counts}/>
          </span>
          <span className="fl-chevron"><Icon name="down" size={14}/></span>
        </button>
        {open && <div className="fl-group-body">
          {group.findings.map(f => <FindingCard key={f.id} finding={f} tab={tab} selected={f.id === currentId} onSelect={onSelect}/>)}
        </div>}
      </section>
    })}
    {!groups.length && <div className="empty">
      <span className={`icon-box ${tab === 'pending' && !filtering ? 'success' : ''}`}><Icon name={tab === 'pending' && !filtering ? 'check' : 'search'}/></span>
      <b>{filtering ? 'No matching findings' : tab === 'pending' ? 'Queue cleared' : 'Nothing reviewed yet'}</b>
      <p>{filtering ? 'Try a different search or criticality.' : tab === 'pending' ? 'All findings have been reviewed.' : 'Approved and rejected findings will appear here.'}</p>
    </div>}
  </div>
}
