import { useState } from 'react'
import Icon from './Icon'
import Badge from './Badge'
import Portal from './Portal'
import RegulationSummary from './RegulationSummary'
import LoadState from './LoadState'
import { useApp } from '../context/AppContext'
import { useCircularGaps } from '../hooks/useCircularGaps'
import { useFindings } from '../hooks/useFindings'
import { useActions } from '../hooks/useActions'
import { useExportCircular } from '../hooks/useExportCircular'
import { useRunGapAnalysis } from '../hooks/useRunGapAnalysis'
import { downloadCsv } from '../utils/downloadCsv'
import { useEscape, initialsOf } from '../utils/hooks'
import { capitalize } from '../api/mappers/text'
import { ACTION_STATUS_LABELS } from '../api/mappers/action'
import { clauseText } from '../api/mappers/finding'

const STAGES = ['Assigned', 'In progress', 'Submitted for verification', 'Verified closed']
const SEVERITIES = ['Critical', 'High', 'Medium', 'Low']

// Where one flagged obligation (a finding) stands: waiting for assignment, rejected, or being worked on.
function trackFinding(finding, actions) {
  if (finding.status === 'Pending review') return { state: 'unassigned', step: 0 }
  if (finding.status === 'Rejected') return { state: 'rejected', step: 0 }
  // A person only receives their own actions, so the finding's own record of its action is the fallback.
  const action = actions.find(a => a.findingCodes.includes(finding.code))
  const stage = action ? action.status : ACTION_STATUS_LABELS[finding.actionStage] || 'Assigned'
  return { state: 'assigned', step: STAGES.indexOf(stage) + 1, stage, owner: action ? action.owner : finding.owner }
}

function controlOf(obligation) {
  const id = obligation.gap_assessment.control_ids[0]
  const match = obligation.matches.find(m => m.node_id === id)
  return id ? `${id} · ${match?.title || ''}` : 'Covered by existing policy'
}

// One row per applicable, assessed obligation: gaps come from the review queue, the rest are already covered.
function buildRows(obligations, findings, actions) {
  return obligations.map(obligation => {
    const assessment = obligation.gap_assessment
    if (obligation.applicable === false || !assessment) return null
    const finding = findings.find(f => f.id === obligation.id)
    if (assessment.coverage === 'covered' || !finding) {
      return {
        key: `c${obligation.id}`, clause: finding?.clause || clauseText(obligation.clause_ref, obligation.clause_detail), title: obligation.topic,
        severity: capitalize(assessment.severity || 'low'), control: controlOf(obligation), track: { state: 'covered', step: 4 },
      }
    }
    return { key: `f${finding.id}`, clause: finding.clause, title: finding.title, severity: finding.severity, due: finding.due, finding, track: trackFinding(finding, actions) }
  }).filter(Boolean)
}

const exportStatus = track => track.state === 'assigned' ? track.stage : { covered: 'Covered', rejected: 'Rejected', unassigned: 'Not assigned' }[track.state]

function progressLabel(track) {
  if (track.state === 'assigned') return `${track.stage} · ${track.step * 25}%`
  return { covered: 'Covered', unassigned: 'Not assigned', rejected: 'Rejected' }[track.state]
}

function ObligationRow({ row, onReview }) {
  const { track, finding } = row
  const detail = [row.clause, row.severity, row.due ? `due ${row.due}` : row.control].filter(Boolean).join(' · ')
  return <div className={`ob-row ${track.state}`}>
    <span className={`severity-dot ${row.severity.toLowerCase()}`}/>
    <div className="ob-main"><b title={row.title}>{row.title}</b><small title={detail}>{detail}</small></div>
    <div className="ob-progress">
      <div className={`ob-steps ${track.state === 'covered' ? 'done' : ''}`} aria-hidden>{STAGES.map((s, i) => <i key={s} className={i < track.step ? 'on' : ''}/>)}</div>
      <small className={track.state}>{progressLabel(track)}</small>
    </div>
    <div className="ob-side">
      {track.state === 'covered' && <Badge tone="success"><i/> Covered</Badge>}
      {track.state === 'assigned' && <span className="ob-owner" title={track.owner}><span className="avatar">{initialsOf(track.owner)}</span><b>{track.owner}</b></span>}
      {track.state === 'unassigned' && (onReview
        ? <button className="ob-link warn" onClick={() => onReview(finding.id)} title="Open in the review queue to assign an owner">Review <Icon name="arrow" size={12}/></button>
        : <Badge tone="warning">Awaiting review</Badge>)}
      {track.state === 'rejected' && (onReview
        ? <button className="ob-link" onClick={() => onReview(finding.id)}>View <Icon name="arrow" size={12}/></button>
        : <Badge tone="critical">Rejected</Badge>)}
    </div>
  </div>
}

// Details for one regulation, split into an overview and the full obligations list.
// Everyone can read it; administrators (`canManage`) can re-run the analysis or remove it.
// `onReview` lets officers jump to the review queue.
export default function RegulationModal({ circular, canManage, onClose, onReview, onRemove }) {
  const { notify } = useApp()
  const gapsQuery = useCircularGaps(circular.id)
  const findingsQuery = useFindings()
  const actionsQuery = useActions()
  const exporter = useExportCircular()
  const rerun = useRunGapAnalysis()
  const [tab, setTab] = useState('overview')
  const [filter, setFilter] = useState('all')
  const [confirming, setConfirming] = useState(false)
  useEscape(onClose)

  const queries = [gapsQuery, findingsQuery, actionsQuery]
  const obligations = gapsQuery.data || []
  const rows = buildRows(obligations, findingsQuery.data || [], actionsQuery.data || [])
  const notApplicable = obligations.filter(o => o.applicable === false).length
  const verified = obligations.filter(o => o.quote_verified).length
  const verifiedShare = obligations.length ? Math.round((verified / obligations.length) * 100) : 0
  const count = state => rows.filter(r => r.track.state === state).length
  const covered = count('covered')
  const assigned = count('assigned')
  const waiting = count('unassigned')
  const rejected = count('rejected')
  const counted = rows.filter(r => r.track.state !== 'rejected')
  const overall = counted.length ? Math.round(counted.reduce((sum, r) => sum + r.track.step * 25, 0) / counted.length) : 0

  const filters = [['all', 'All', rows.length], ['unassigned', 'Needs review', waiting], ['assigned', 'Assigned', assigned], ['covered', 'Covered', covered]]
  const visible = filter === 'all' ? rows : rows.filter(r => r.track.state === filter)
  const segments = [['covered', 'Covered', covered], ['assigned', 'Assigned', assigned], ['unassigned', 'Not assigned', waiting], ['rejected', 'Rejected', rejected]]

  const exportRows = rows.map(r => [circular.title, circular.no, r.clause, r.title, r.severity, r.control || r.finding.control, r.due || '', r.track.owner || r.finding?.owner || '', exportStatus(r.track), `${r.track.step * 25}%`])

  const facts = [
    ['Issuer', circular.issuer],
    ['Reference', circular.no],
    ['Type', circular.type],
    ['Published', circular.date],
    ['Effective', circular.effective],
    ['Added to Aegis', `${circular.added} · ${circular.fileName}`],
  ]

  const downloadJson = () => exporter.mutate({ id: circular.id, fileName: `${circular.no}.json` }, {
    onError: error => notify(`The export could not be downloaded: ${error.message}`, 'error'),
  })
  const runAgain = () => rerun.mutate(circular.id, {
    onSuccess: () => { notify('Gap analysis restarted. The register shows its progress.', 'info'); onClose() },
    onError: error => notify(error.message, 'error'),
  })

  return <Portal><div className="modal-backdrop reg-backdrop" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <div className="modal reg-modal" role="dialog" aria-modal="true" aria-label={circular.title}>
      <header className="reg-head">
        <span className={`reg-logo lg ${circular.reg.toLowerCase()}`}>{circular.reg.slice(0, 2)}</span>
        <div>
          <h2>{circular.title}</h2>
          <p>{circular.reg} · {circular.type} · {circular.no} · Published {circular.date}</p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close"><Icon name="close"/></button>
      </header>

      <div className="reg-tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'overview'} className={tab === 'overview' ? 'active' : ''} onClick={() => setTab('overview')}><Icon name="file" size={14}/> Overview</button>
        <button role="tab" aria-selected={tab === 'obligations'} className={tab === 'obligations' ? 'active' : ''} onClick={() => setTab('obligations')}><Icon name="review" size={14}/> Obligations <span>{rows.length}</span>{waiting > 0 && <i title={`${waiting} awaiting review`}/>}</button>
      </div>

      <div className="reg-body">
        {circular.processing && <div className="ov-processing"><span className="spinner" aria-hidden/><span><b>{circular.status}</b> · results update when processing finishes.</span></div>}
        {circular.failed && <div className="confirm-box"><Icon name="alert" size={16}/><span>Processing failed: {circular.error}</span></div>}
        <LoadState queries={queries} label="Loading obligations…"/>

        {tab === 'overview' && <>
          <RegulationSummary summary={circular.summary}/>
          <div className="ov-grid">
            <section className="ov-card ov-facts">
              <h4>Source document</h4>
              <dl>{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd title={value}>{value}</dd></div>)}</dl>
            </section>

            <section className="ov-card">
              <div className="ov-head"><b>Progress at a glance</b><span>{overall}% compliant</span></div>
              <div className="ov-bar" role="img" aria-label="Obligation status breakdown">{segments.map(([id, label, n]) => n > 0 && <i key={id} className={id} style={{ flex: n }} title={`${label}: ${n}`}/>)}</div>
              <div className="ov-legend">{segments.filter(([, , n]) => n > 0).map(([id, label, n]) => <span key={id}><i className={id}/>{label}<b>{n}</b></span>)}</div>
              <div className="ov-sev">{SEVERITIES.map(s => <span key={s} className={s.toLowerCase()}>{s}<b>{rows.filter(r => r.severity === s).length}</b></span>)}</div>
            </section>
          </div>

          <div className="detail-summary"><section><b>{circular.obligations}</b><span>Obligations</span></section><section><b>{circular.gaps}</b><span>Open gaps</span></section><section><b>{notApplicable}</b><span>Not applicable to us</span></section><section><b>{verifiedShare}%</b><span>Citations verified</span></section></div>
          <div className="ov-verified"><Icon name="badgeCheck" size={18}/><b>{verified} of {obligations.length} citations verified</b><span>Each quoted clause was matched word for word against the original publication.</span></div>
        </>}

        {tab === 'obligations' && <>
          <div className="ob-top">
            <div className="ob-filters" role="tablist" aria-label="Filter obligations">
              {filters.map(([id, label, n]) => <button key={id} role="tab" aria-selected={filter === id} className={filter === id ? 'active' : ''} onClick={() => setFilter(id)}>{label}<span>{n}</span></button>)}
            </div>
            <div className="ob-overall"><span>Compliance</span><div className="ob-bar"><i style={{ width: `${overall}%` }}/></div><b>{overall}%</b></div>
          </div>
          {visible.length > 0
            ? <div className="ob-list">{visible.map(row => <ObligationRow key={row.key} row={row} onReview={onReview}/>)}</div>
            : <div className="ob-empty"><span className="icon-box"><Icon name="check"/></span><b>{rows.length ? 'Nothing in this view' : 'No obligations yet'}</b><p>{rows.length ? 'Try another filter to see the other obligations.' : 'Obligations appear here once the document has been analyzed.'}</p></div>}
          {notApplicable > 0 && <p className="ob-note">{notApplicable} obligation{notApplicable === 1 ? '' : 's'} in this document {notApplicable === 1 ? 'does' : 'do'} not apply to the organisation and {notApplicable === 1 ? 'is' : 'are'} not listed.</p>}
        </>}
      </div>

      <footer className="reg-foot">
        {confirming && <div className="confirm-box"><Icon name="alert" size={16}/><span>Remove <b>{circular.title}</b> from Aegis? Its obligations, findings and actions are deleted; the audit trail keeps a record. This can’t be undone.</span></div>}
        <div className="modal-actions">
          {confirming
            ? <><button className="secondary" onClick={() => setConfirming(false)}>Keep regulation</button><button className="primary danger" onClick={onRemove}><Icon name="trash" size={15}/> Yes, remove</button></>
            : <>
              {onRemove && <button className="danger-outline" onClick={() => setConfirming(true)} disabled={circular.processing}><Icon name="trash" size={15}/> Remove</button>}
              {canManage && <button className="secondary" onClick={runAgain} disabled={circular.processing || rerun.isPending}><Icon name="rotate" size={15}/> Re-run analysis</button>}
              <button className="secondary" onClick={downloadJson} disabled={circular.processing || exporter.isPending}><Icon name="download" size={15}/> Export JSON</button>
              <button className="secondary" onClick={() => downloadCsv(`${circular.reg}-obligations.csv`, [['Regulation', 'Reference', 'Clause', 'Obligation', 'Severity', 'Control', 'Due', 'Owner', 'Status', 'Progress'], ...exportRows])}><Icon name="download" size={15}/> Export CSV</button>
              <button className="primary" onClick={onClose}>Close</button>
            </>}
        </div>
      </footer>
    </div>
  </div></Portal>
}
