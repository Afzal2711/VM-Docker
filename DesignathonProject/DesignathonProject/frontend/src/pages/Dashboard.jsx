import Icon from '../components/Icon'
import Badge from '../components/Badge'
import Topbar from '../components/Topbar'
import Metric from '../components/Metric'
import LoadState from '../components/LoadState'
import { isReady } from '../utils/queries'
import { useApp } from '../context/AppContext'
import { useFindings } from '../hooks/useFindings'
import { useActions } from '../hooks/useActions'
import { useCirculars } from '../hooks/useCirculars'
import { downloadCsv } from '../utils/downloadCsv'
import { openGaps, obligationCounts, overdueActions, severityCounts, systemExposure } from '../utils/compliance'

const SEVERITY = [['critical', 'Critical', '#d74a4a'], ['high', 'High', '#e68c45'], ['medium', 'Medium', '#e1bd52'], ['low', 'Low', '#879cc2']]
const DUE_SOON_DAYS = 30

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

// Findings with a target date first, soonest first.
const byDeadline = (a, b) => (a.days ?? Infinity) - (b.days ?? Infinity)

const listOf = names => (names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : names[0] || '')

export default function Dashboard() {
  const { user, navigate, openFinding } = useApp()
  const findingsQuery = useFindings()
  const actionsQuery = useActions()
  const circularsQuery = useCirculars()
  const queries = [findingsQuery, actionsQuery, circularsQuery]
  const firstName = user.name.split(' ')[0]
  const top = action => <Topbar title={`${greeting()}, ${firstName}`} subtitle="Here’s what needs your attention today." action={action}/>

  if (!isReady(queries)) return <>{top(null)}<div className="page-content"><LoadState queries={queries} label="Loading your compliance overview…"/></div></>

  const findings = findingsQuery.data
  const actions = actionsQuery.data
  const circulars = circularsQuery.data
  const analysed = circulars.filter(c => !c.processing)
  const processing = circulars.length - analysed.length
  const regulatorNames = [...new Set(analysed.map(c => c.reg))]

  const pendingList = findings.filter(f => f.status === 'Pending review').sort(byDeadline)
  const dueSoon = pendingList.filter(f => f.days !== null && f.days <= DUE_SOON_DAYS).length
  const upcoming = pendingList.filter(f => f.days !== null).slice(0, 3)

  const obligations = obligationCounts(findings, actions)
  const gaps = openGaps(findings, actions)
  const bySeverity = severityCounts(gaps)
  const systems = systemExposure(gaps).slice(0, 4)
  const overdue = overdueActions(actions)
  const closed = actions.filter(a => a.status === 'Verified closed').length

  // Donut segments are sized from the open gap counts.
  let start = 0
  const stops = SEVERITY.map(([key, , color]) => {
    const from = start
    start += gaps.length ? (bySeverity[key] / gaps.length) * 100 : 0
    return `${color} ${from}% ${start}%`
  })
  const donut = { background: gaps.length ? `conic-gradient(${stops.join(', ')})` : 'conic-gradient(#eeeef2 0 100%)' }

  const exportReport = () => downloadCsv('aegis-compliance-report.csv', [
    ['Finding', 'Regulator', 'Reference', 'Clause', 'Coverage', 'Severity', 'Confidence', 'Owner', 'Due', 'Status'],
    ...findings.map(f => [f.title, f.regulator, f.circularNo, f.clause, f.coverage, f.severity, f.confidence, f.owner, f.due || '', f.status]),
  ])

  return <>
    {top(<button className="secondary" onClick={exportReport}><Icon name="download" size={16}/> Export report</button>)}
    <div className="page-content">
      <div className="notice"><span className="icon-box"><Icon name="sparkle"/></span><div>
        <b>{analysed.length} regulatory update{analysed.length === 1 ? '' : 's'} analyzed{processing ? ` · ${processing} processing` : ''}</b>
        <p>{analysed.length ? `Aegis identified ${gaps.length} open gap${gaps.length === 1 ? '' : 's'} across ${listOf(regulatorNames)} publications.` : 'Add a regulation to start the analysis.'}</p>
      </div><button onClick={() => navigate('review')}>Review findings <Icon name="arrow" size={15}/></button></div>
      <div className="metrics">
        <Metric label="Open obligations" value={String(obligations.open)} note={`${obligations.awaiting} awaiting assignment`} icon="file" tone="purple" onClick={() => navigate('circulars')}/>
        <Metric label="Pending review" value={String(pendingList.length)} note={`${dueSoon} due within ${DUE_SOON_DAYS} days`} icon="review" tone="amber" onClick={() => navigate('review')}/>
        <Metric label="Actions overdue" value={String(overdue.length)} note={overdue.length ? 'Requires attention' : 'None past due'} icon="clock" tone="red" onClick={() => navigate('actions')}/>
        <Metric label="Actions closed" value={String(closed)} note={`of ${actions.length} actions`} icon="check" tone="green" onClick={() => navigate('actions')}/>
      </div>
      <div className="dashboard-grid">
        <section className="panel span-2">
          <div className="panel-head"><div><h2>Priority review queue</h2><p>AI findings waiting for officer sign-off</p></div><button className="text-btn" onClick={() => navigate('review')}>View all <Icon name="arrow" size={14}/></button></div>
          <div className="finding-list">{pendingList.slice(0, 4).map(f => <button key={f.id} className="finding-row" onClick={() => openFinding(f.id)}>
            <div className={`severity-dot ${f.severity.toLowerCase()}`}></div>
            <div className="finding-main"><b title={f.title}>{f.title}</b><span>{f.regulator} · {f.clause} · <strong>{f.confidence}% confidence</strong></span></div>
            <Badge tone={f.severity.toLowerCase()}>{f.severity}</Badge>
            <div className="due"><small>Due</small><span>{f.due || '—'}</span></div><Icon name="chevron" size={16}/>
          </button>)}
          {!pendingList.length && <div className="empty"><span className="icon-box success"><Icon name="check"/></span><b>Queue cleared</b><p>Every finding has been signed off.</p></div>}</div>
        </section>
        <section className="panel">
          <div className="panel-head"><div><h2>Risk distribution</h2><p>Open gaps by severity</p></div><button className="icon-button small" onClick={() => navigate('review')} title="Open findings"><Icon name="arrow"/></button></div>
          <div className="risk-chart">
            <div className="donut" style={donut}><div><b>{gaps.length}</b><span>Open gaps</span></div></div>
            <div className="legend">
              {SEVERITY.map(([key, label]) => <div key={key}><i className={key}/><span>{label}</span><b>{bySeverity[key]}</b></div>)}
            </div>
          </div>
        </section>
        <section className="panel half">
          <div className="panel-head"><div><h2>Upcoming deadlines</h2><p>Target dates of findings awaiting review</p></div></div>
          <div className="deadlines">{upcoming.map(f => <button key={f.id} className="deadline-row" onClick={() => openFinding(f.id)}><span className={f.days < 15 ? 'urgent' : ''}><b>{f.days}</b><small>days</small></span><div><b>{f.title}</b><small>{f.regulator} · {f.due}</small></div></button>)}
          {!upcoming.length && <div className="empty"><span className="icon-box success"><Icon name="check"/></span><b>No upcoming deadlines</b><p>Nothing is waiting on review.</p></div>}</div>
        </section>
        <section className="panel half">
          <div className="panel-head"><div><h2>Most affected systems</h2><p>Systems with active regulatory gaps</p></div></div>
          <div className="systems-bars">{systems.length
            ? systems.map(([name, n]) => <div key={name}><span>{name}</span><div><i style={{ width: `${Math.round((n / systems[0][1]) * 100)}%` }}/></div><b>{n}</b></div>)
            : <p className="systems-empty">No open gaps right now.</p>}</div>
          <div className="systems-foot"><span>Highest exposure</span><b>{systems.length ? `${systems[0][0]} · ${systems[0][1]} gaps` : '—'}</b></div>
        </section>
      </div>
    </div>
  </>
}
