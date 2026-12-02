import { useMemo, useRef, useState } from 'react'
import Icon from './Icon'
import { useApp } from '../context/AppContext'
import { useOutsideClick } from '../utils/hooks'
import { useFindings } from '../hooks/useFindings'
import { useCirculars } from '../hooks/useCirculars'
import { useAuditLog } from '../hooks/useAuditLog'
import { useSources } from '../hooks/useSources'

const EMPTY = []

export default function Topbar({ title, subtitle, action }) {
  const { role, navigate, openFinding, unread, setUnread } = useApp()
  const sources = useSources(role === 'admin').data || EMPTY
  const findings = useFindings({ enabled: role === 'officer' }).data || EMPTY
  const circulars = useCirculars().data || EMPTY
  const latest = useAuditLog({ limit: 1 }).data?.[0]
  const [searching, setSearching] = useState(false)
  const [query, setQuery] = useState('')
  const [notices, setNotices] = useState(false)
  const searchRef = useRef(null)
  const noticeRef = useRef(null)

  const closeSearch = () => { setSearching(false); setQuery('') }
  useOutsideClick(searchRef, closeSearch, searching)
  useOutsideClick(noticeRef, () => setNotices(false), notices)

  const results = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return []
    if (role === 'admin') {
      return sources
        .filter(s => `${s.name} ${s.type}`.toLowerCase().includes(q))
        .slice(0, 5)
        .map(s => ({ key: `source-${s.id}`, icon: 'book', title: s.name, sub: `${s.type} · ${s.chunk_count} chunks`, run: () => navigate('sources') }))
    }
    const matchedFindings = findings
      .filter(f => `${f.title} ${f.regulator} ${f.clause} ${f.owner}`.toLowerCase().includes(q))
      .slice(0, 4)
      .map(f => ({ key: `finding-${f.id}`, icon: 'review', title: f.title, sub: `${f.regulator} · ${f.clause}`, run: () => openFinding(f.id) }))
    const matchedCirculars = circulars
      .filter(c => `${c.title} ${c.reg} ${c.no}`.toLowerCase().includes(q))
      .slice(0, 3)
      .map(c => ({ key: `circular-${c.id}`, icon: 'file', title: c.title, sub: `${c.reg} · ${c.no}`, run: () => navigate(role === 'admin' ? 'regulations' : 'circulars') }))
    return [...matchedFindings, ...matchedCirculars]
  }, [query, role, sources, findings, circulars, navigate, openFinding])

  const urgent = findings.filter(f => f.status === 'Pending review' && f.days !== null && f.days <= 30).length
  const needsReview = sources.filter(s => s.status !== 'Indexed').length
  const processing = circulars.filter(c => c.processing).length
  const failed = circulars.filter(c => c.failed).length
  const activity = latest
    ? { icon: 'history', tone: 'success', title: `${latest.action}: ${latest.target}`, sub: `${latest.person} · ${latest.time}`, run: () => navigate(role === 'admin' ? 'regulations' : 'audit') }
    : { icon: 'history', tone: 'success', title: 'No activity yet', sub: 'Audit trail', run: () => navigate(role === 'admin' ? 'regulations' : 'audit') }
  const notifications = role === 'admin'
    ? [
        { icon: 'alert', tone: '', title: needsReview ? `${needsReview} source${needsReview === 1 ? '' : 's'} need${needsReview === 1 ? 's' : ''} review` : 'All sources are indexed', sub: 'Knowledge sources', run: () => navigate('sources') },
        { icon: failed ? 'alert' : 'check', tone: failed ? '' : 'success', title: processing ? `${processing} regulation${processing === 1 ? '' : 's'} processing` : failed ? `${failed} regulation${failed === 1 ? '' : 's'} failed to process` : 'All regulations analysed', sub: 'Ingestion activity', run: () => navigate('ingestion') },
      ]
    : role === 'officer'
      ? [
          { icon: 'alert', tone: '', title: urgent ? `${urgent} finding${urgent === 1 ? '' : 's'} due within 30 days` : 'No urgent findings', sub: urgent ? 'Awaiting officer review' : 'You’re on track', run: () => navigate('review') },
          activity,
        ]
      : [activity]

  const openNotice = item => { setUnread(false); setNotices(false); item.run() }
  const pick = item => { closeSearch(); item.run() }

  return <header className="topbar"><div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div><div className="top-actions">
    {searching && <div className="global-search" ref={searchRef}>
      <Icon name="search" size={15}/>
      <input autoFocus value={query} onChange={e => setQuery(e.target.value)} placeholder={role === 'admin' ? 'Search knowledge sources...' : role === 'officer' ? 'Search findings and regulations...' : 'Search regulations...'} onKeyDown={e => {
        if (e.key === 'Escape') closeSearch()
        if (e.key === 'Enter' && results[0]) pick(results[0])
      }}/>
      <button onClick={closeSearch} aria-label="Close search"><Icon name="close" size={14}/></button>
      {query.trim() && <div className="search-results">
        {results.length ? results.map(r => <button key={r.key} onClick={() => pick(r)}><span className="icon-box"><Icon name={r.icon} size={14}/></span><span><b>{r.title}</b><small>{r.sub}</small></span></button>)
          : <div className="search-empty">No results for “{query.trim()}”</div>}
      </div>}
    </div>}
    {action}<button className="icon-button" onClick={() => searching ? closeSearch() : setSearching(true)} title="Search"><Icon name="search"/></button>
    <div className="notice-anchor" ref={noticeRef}>
      <button className="icon-button notification" onClick={() => setNotices(!notices)} title="Notifications" aria-expanded={notices}><Icon name="bell"/>{unread && <i/>}</button>
      {notices && <div className="notification-popover"><div><b>Notifications</b>{unread ? <button className="text-btn" onClick={() => setUnread(false)}>Mark all as read</button> : <small>All caught up</small>}</div>
        {notifications.map(item => <button key={item.title} onClick={() => openNotice(item)}><span className={`icon-box ${item.tone}`}><Icon name={item.icon} size={15}/></span><span><b>{item.title}</b><small>{item.sub}</small></span></button>)}
      </div>}
    </div>
  </div></header>
}
