import { useEffect, useRef, useState } from 'react'
import Icon from '../components/Icon'
import Badge from '../components/Badge'
import Topbar from '../components/Topbar'
import OwnerSelect from '../components/OwnerSelect'
import LoadState from '../components/LoadState'
import CompanyHandling from '../components/review/CompanyHandling'
import FindingList from '../components/review/FindingList'
import '../components/review/review-layout.css'
import { isReady } from '../utils/queries'
import { useApp } from '../context/AppContext'
import { useFindings } from '../hooks/useFindings'
import { useOwners } from '../hooks/useOwners'
import { useReviewFinding } from '../hooks/useReviewFinding'
import { useUpdateAction } from '../hooks/useUpdateAction'
import { useViewSource } from '../hooks/useViewSource'
import { timeLeft, todayIso } from '../utils/dates'
import { groupByRegulation, searchFindings, severityCounts } from '../utils/findingGroups'

const STANCE_LABELS = { supports: 'Supports', partially_supports: 'Partly supports', contradicts: 'Contradicts', unrelated: 'Unrelated' }

const COVERAGE_TONE = { Covered: 'ok', Partial: 'warn', Gap: 'bad' }
const VERDICT = {
  Covered: { icon: 'circleCheck', title: 'Already covered', text: 'Existing policy and controls meet this obligation.' },
  Partial: { icon: 'alert', title: 'Partly covered', text: 'Some requirements are met; the rest need a change.' },
  Gap: { icon: 'shieldAlert', title: 'Not covered', text: 'Nothing in the company covers this obligation yet.' },
}
const STEP_ICON = { ok: 'check', warn: 'alert', bad: 'close', active: 'badgeCheck' }

function ConfidenceRing({ value }) {
  const radius = 23
  const length = 2 * Math.PI * radius
  const tone = value >= 80 ? 'high' : value >= 60 ? 'mid' : 'low'
  return <div className={`rv-ring ${tone}`} title={`AI confidence ${value}%`}>
    <div className="rv-ring-dial">
      <svg viewBox="0 0 56 56" aria-hidden><circle className="track" cx="28" cy="28" r={radius}/><circle className="fill" cx="28" cy="28" r={radius} style={{ strokeDasharray: length, strokeDashoffset: length * (1 - value / 100) }}/></svg>
      <b>{value}%</b>
    </div>
    <small>AI confidence</small>
  </div>
}

// Where the finding stands, from the regulation's clause to the officer's decision. Each step opens its pane.
function ReviewFlow({ finding, locked, onJump }) {
  const rejected = finding.decision === 'Rejected'
  const steps = [
    { key: 'source', title: 'Regulation clause', main: finding.clause, note: finding.quoteVerified ? 'Quote verified in the source' : 'Check the quote', state: finding.quoteVerified ? 'ok' : 'warn' },
    { key: 'mapping', title: 'Company mapping', main: VERDICT[finding.coverage]?.title || finding.coverage, note: finding.policy.split(' · ')[0], state: COVERAGE_TONE[finding.coverage] || 'warn' },
    { key: 'action', title: 'Proposed action', main: finding.actionCode ? finding.owner : 'No action needed', note: finding.actionCode ? (finding.due ? `Due ${finding.due}` : 'Target date not set') : 'Existing controls suffice', state: 'ok' },
    { key: 'decision', title: 'Officer sign-off', main: locked ? (rejected ? 'Rejected' : 'Approved') : 'Waiting for you', note: locked ? (finding.reviewedBy ? `by ${finding.reviewedBy}` : 'Decision recorded') : 'Approve, edit or reject', state: locked ? (rejected ? 'bad' : 'ok') : 'active' },
  ]
  return <ol className="rv-flow" aria-label="Review progress">
    {steps.map((step, i) => <li key={step.key} className={`rv-step ${step.state}`}>
      <button type="button" onClick={() => onJump(step.key)}>
        <span className="rv-step-icon"><Icon name={STEP_ICON[step.state]} size={14}/></span>
        <span className="rv-step-text"><small>Step {i + 1} · {step.title}</small><b title={step.main}>{step.main}</b><em title={step.note}>{step.note}</em></span>
      </button>
      {i < steps.length - 1 && <i className="rv-link" aria-hidden/>}
    </li>)}
  </ol>
}

function PaneHead({ number, title, label, children }) {
  return <header className="rv-card-head"><span className="rv-num">{number}</span><div><b>{title}</b><small>{label}</small></div>{children}</header>
}

const Connector = () => <div className="rv-arrow" aria-hidden><span><Icon name="chevron" size={13}/></span></div>

export default function ReviewQueue({ initialId = null }) {
  const { notify } = useApp()
  const source = useViewSource()
  const findingsQuery = useFindings()
  const ownersQuery = useOwners()
  const review = useReviewFinding()
  const updateAction = useUpdateAction()
  const findings = findingsQuery.data || []
  const owners = ownersQuery.data || []

  const pending = findings.filter(f => f.status === 'Pending review')
  const reviewed = findings.filter(f => f.status !== 'Pending review')
  const initial = findings.find(f => f.id === initialId)
  const [tab, setTab] = useState(initial && initial.status !== 'Pending review' ? 'reviewed' : 'pending')
  const [query, setQuery] = useState('')
  const [severity, setSeverity] = useState(null)
  const [selected, setSelected] = useState(initialId)
  const [comment, setComment] = useState('')
  const [commentError, setCommentError] = useState(false)
  // Officer edits to the action and the policy wording, kept per finding until saved or decided.
  const [edits, setEdits] = useState({})
  const commentRef = useRef(null)
  const panes = useRef({})
  const flashTimer = useRef(null)
  const [flash, setFlash] = useState(null)
  useEffect(() => () => window.clearTimeout(flashTimer.current), [])
  const jump = key => {
    const target = key === 'decision' ? panes.current.action : panes.current[key]
    target?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    if (key === 'decision' && !locked) commentRef.current?.focus({ preventScroll: true })
    setFlash(key === 'decision' ? 'action' : key)
    window.clearTimeout(flashTimer.current)
    flashTimer.current = window.setTimeout(() => setFlash(null), 1200)
  }

  const queries = [findingsQuery, ownersQuery]
  // Findings of the open tab that match the search, then narrowed to one criticality and grouped by regulation.
  const searched = searchFindings(tab === 'pending' ? pending : reviewed, query)
  const counts = severityCounts(searched)
  const groups = groupByRegulation(searched, severity)
  const list = groups.flatMap(group => group.findings)
  const current = list.find(f => f.id === selected) || list[0]
  const locked = current ? current.status !== 'Pending review' : true
  const busy = review.isPending || updateAction.isPending
  const switchTab = next => { setTab(next); setQuery(''); setSeverity(null); setSelected(null); setComment(''); setCommentError(false) }
  const select = id => { setSelected(id); setComment(''); setCommentError(false) }

  const edit = current ? edits[current.id] || {} : {}
  const actionText = edit.action ?? current?.action ?? ''
  const draftText = edit.draftText ?? current?.draftText ?? ''
  const patch = changes => setEdits(all => ({ ...all, [current.id]: { ...all[current.id], ...changes } }))
  const changedFields = () => ({
    actionText: edit.action !== undefined && edit.action !== current.action ? edit.action : undefined,
    draftText: edit.draftText !== undefined && edit.draftText !== current.draftText ? edit.draftText : undefined,
  })
  const clearEdits = id => setEdits(all => { const next = { ...all }; delete next[id]; return next })

  const decide = decision => {
    if (decision === 'rejected' && !comment.trim()) {
      setCommentError(true)
      commentRef.current?.focus()
      return
    }
    const finding = current
    review.mutate({ id: finding.id, decision, comment: comment.trim() || null, ...changedFields() }, {
      onSuccess: () => {
        clearEdits(finding.id)
        notify(decision === 'approved'
          ? (finding.actionCode ? `Approved and assigned to ${finding.owner}.` : 'Approved. No remediation action is needed.')
          : 'Finding rejected. The decision was added to the audit trail.')
        const next = list.find(f => f.id !== finding.id && f.status === 'Pending review')
        setSelected(next ? next.id : null)
        setComment('')
        setCommentError(false)
      },
      onError: error => notify(error.message, 'error'),
    })
  }

  const saveEdits = () => {
    const changes = changedFields()
    if (changes.actionText === undefined && changes.draftText === undefined) { notify('There are no edits to save.', 'info'); return }
    const finding = current
    review.mutate({ id: finding.id, comment: comment.trim() || null, ...changes }, {
      onSuccess: () => { clearEdits(finding.id); notify('Draft edits saved and recorded in the audit trail.') },
      onError: error => notify(error.message, 'error'),
    })
  }

  const updatePrimaryAction = (changes, message) => {
    if (!current.actionCode) { notify('This finding has no remediation action to update.', 'info'); return }
    updateAction.mutate({ code: current.actionCode, ...changes }, {
      onSuccess: () => notify(message),
      onError: error => notify(error.message, 'error'),
    })
  }

  const reassign = name => {
    const owner = owners.find(o => o.name === name)
    if (!owner || owner.id === current.ownerId) return
    updatePrimaryAction({ ownerId: owner.id }, `Action reassigned to ${name}.`)
  }

  const changeDate = iso => {
    if (!iso || iso === current.dueIso) return
    updatePrimaryAction({ dueDate: iso }, 'Target date updated.')
  }

  const ownerOptions = current && !owners.some(o => o.name === current.owner)
    ? [{ name: current.owner, role: current.ownerId ? 'Not an active responsible owner' : 'Chosen by the action planner' }, ...owners]
    : owners

  return <>
    <Topbar title="Review queue" subtitle={`${pending.length} AI finding${pending.length === 1 ? '' : 's'} require${pending.length === 1 ? 's' : ''} officer sign-off.`} action={<Badge tone="info"><Icon name="sparkle" size={13}/> AI proposes · You decide</Badge>}/>
    {!isReady(queries) ? <div className="page-content"><LoadState queries={queries} label="Loading the review queue…"/></div> : <div className="review-layout">
      <FindingList tab={tab} onTab={switchTab} pendingCount={pending.length} reviewedCount={reviewed.length} query={query} onQuery={setQuery}
        severity={severity} onSeverity={setSeverity} counts={counts} groups={groups} currentId={current?.id} onSelect={select}/>
      {current ? <div className="review-detail" key={current.id}>
        <div className="detail-title"><div><div><Badge tone={current.severity.toLowerCase()}>{current.severity}</Badge><Badge>{current.coverage}</Badge><Badge>{current.code}</Badge></div><h2>{current.title}</h2><p>{current.regulator} · {current.circular} · {current.clause}</p></div><ConfidenceRing value={current.confidence}/></div>
        <ReviewFlow finding={current} locked={locked} onJump={jump}/>
        <div className="three-pane rv-panes">
          <section ref={el => { panes.current.source = el }} className={`rv-card ${flash === 'source' ? 'flash' : ''}`}>
            <PaneHead number="01" title="What the regulation says" label="Source obligation"/>
            <div className="rv-card-body">
            <div className="source-card"><div><span className={`reg-logo ${current.regulator.toLowerCase()}`}>{current.regulator.slice(0, 2)}</span><div><b title={current.circular}>{current.circular}</b><small title={current.clauseLocator}>{current.clauseLocator}</small>{current.clausePath.length > 1 && <small className="clause-path" title={current.clausePath.join(' › ')}>{current.clausePath.join(' › ')}</small>}</div></div><blockquote>“{current.quote}”</blockquote><button className="text-btn" disabled={source.isPending} onClick={() => source.view(current, { onError: error => notify(error.message, 'error') })}><Icon name="external" size={14}/> {source.isPending ? 'Opening source…' : 'View source extract'}</button></div>
            <div className="rv-plain"><span><Icon name="sparkle" size={12}/> In plain words</span><p>{current.summary}</p></div>
            <div className="pane-facts">
              <div><small>Issuer</small><b title={current.issuer}>{current.issuer}</b></div>
              <div><small>Reference</small><b title={current.circularNo}>{current.circularNo}</b></div>
              <div><small>Due date</small><b>{current.due || '—'}</b></div>
              <div><small>Time left</small><b className={current.days !== null && current.days <= 7 ? 'rv-urgent' : ''}>{timeLeft(current.days)}</b></div>
            </div>
            <div className="pane-foot"><span><Icon name={current.quoteVerified ? 'badgeCheck' : 'alert'} size={14}/> {current.quoteVerified ? 'Quote matched word for word in the original publication' : 'Quote could not be matched exactly; check the source'}</span></div>
            </div>
          </section>
          <Connector/>
          <section ref={el => { panes.current.mapping = el }} className={`rv-card ${flash === 'mapping' ? 'flash' : ''}`}>
            <PaneHead number="02" title="How the company is covered" label="Internal mapping"/>
            <div className="rv-card-body">
            <div className={`rv-verdict ${COVERAGE_TONE[current.coverage] || 'warn'}`}>
              <span className="rv-verdict-icon"><Icon name={VERDICT[current.coverage]?.icon || 'alert'} size={16}/></span>
              <div><b>{VERDICT[current.coverage]?.title || current.coverage}</b><small>{VERDICT[current.coverage]?.text}</small></div>
            </div>
            <div className="coverage-track" aria-label={`Coverage: ${current.coverage}`}>{['Gap', 'Partial', 'Covered'].map(level => <span key={level} className={`${level.toLowerCase()} ${current.coverage === level ? 'on' : ''}`}>{level}</span>)}</div>
            <CompanyHandling handling={current.handling}/>
            {current.missing.length > 0 && <><h4>What is missing</h4><ul className="rv-missing">{current.missing.map(m => <li key={m}><Icon name="close" size={11}/><span>{m}</span></li>)}</ul></>}
            <details className="rv-more">
              <summary>Why the AI decided this{current.evidence.length ? ` · ${current.evidence.length} evidence item${current.evidence.length === 1 ? '' : 's'}` : ''}<Icon name="down" size={13}/></summary>
              <div>
                <p>{current.rationale}</p>
                {current.evidence.length > 0 && <ul className="evidence-list">{current.evidence.map((e, i) => <li key={`${e.node_id}-${i}`}><b>{e.node_id}</b> <Badge tone={e.stance === 'contradicts' ? 'critical' : e.stance === 'supports' ? 'success' : 'warning'}>{STANCE_LABELS[e.stance] || e.stance}</Badge><q>{e.value}</q></li>)}</ul>}
              </div>
            </details>
            <div className="pane-foot"><span>AI confidence</span><div className="confidence-bar"><i style={{ width: `${current.confidence}%` }}/></div><b>{current.confidence}%</b></div>
            </div>
          </section>
          <Connector/>
          <section ref={el => { panes.current.action = el }} className={`rv-card ${flash === 'action' ? 'flash' : ''}`}>
            <PaneHead number="03" title="What needs to happen" label="Proposed action">{current.actionCode && <Badge>{current.actionCode}</Badge>}</PaneHead>
            <div className="rv-card-body">
            <label htmlFor="owner-select">Responsible owner</label>
            <OwnerSelect id="owner-select" value={current.owner} options={ownerOptions} disabled={locked || busy || !current.actionCode} onChange={reassign}/>
            <label htmlFor="action-plan">Action plan</label>
            <textarea id="action-plan" value={actionText} readOnly={locked} onChange={e => patch({ action: e.target.value })}/>
            {current.draft || draftText
              ? <div className="draft-box">
                <div className="draft-head"><span><Icon name="sparkle" size={12}/> Drafted policy update</span><small>{current.draft?.section || current.policy}</small></div>
                {current.draft && <p className="draft-current"><b>Current wording:</b> {current.draft.before}</p>}
                <label htmlFor="policy-draft">Proposed wording</label>
                <textarea id="policy-draft" value={draftText} readOnly={locked} onChange={e => patch({ draftText: e.target.value })}/>
                {current.draft?.note && <small className="draft-note">{current.draft.note}</small>}
              </div>
              : <div className="draft-box"><div className="draft-head"><span><Icon name="sparkle" size={12}/> Drafted policy update</span></div><p className="draft-current">{current.coverage === 'Covered' ? 'The existing policy already covers this obligation, so no wording change was drafted.' : 'No policy wording change was drafted for this finding.'}</p></div>}
            <label htmlFor="officer-comment">Officer comment</label>
            <textarea id="officer-comment" ref={commentRef} className={`comment ${commentError ? 'invalid' : ''}`} placeholder={locked ? 'No comment recorded' : 'Required when rejecting a finding...'} value={locked ? current.reviewerComment || '' : comment} readOnly={locked} onChange={e => { setComment(e.target.value); if (e.target.value.trim()) setCommentError(false) }}/>
            {commentError && <div className="field-error" role="alert"><Icon name="alert" size={12}/> Add an officer comment before rejecting this finding.</div>}
            <div className="date-row pane-end">
              <span><small>Target date</small><input type="date" className="date-input" value={current.dueIso || ''} min={todayIso()} disabled={locked || busy || !current.actionCode} onChange={e => changeDate(e.target.value)} aria-label="Target date"/></span>
              <span><small>Target policy</small><b>{current.policy.split(' · ')[0]}</b></span>
            </div>
            </div>
          </section>
        </div>
        {!locked ? <div className="decision-bar"><span><Icon name="shield" size={16}/> Your decision will be recorded in the immutable audit trail.</span><div><button className="danger-outline" disabled={busy} onClick={() => decide('rejected')}>Reject</button><button className="secondary" disabled={busy} onClick={saveEdits}><Icon name="save" size={15}/> Save edits</button><button className="primary" disabled={busy} onClick={() => decide('approved')}><Icon name="check" size={16}/> {current.actionCode ? 'Approve & assign' : 'Approve'}</button></div></div> :
          <div className={`decision-bar decided ${current.decision === 'Rejected' ? 'rejected' : ''}`}><span><Icon name={current.decision === 'Rejected' ? 'ban' : 'check'}/> {current.decision === 'Rejected' ? 'This finding was rejected' : current.actionCode ? `Approved and assigned to ${current.owner}` : 'Approved'}{current.reviewedBy ? ` by ${current.reviewedBy}` : ''}{current.edited && current.decision !== 'Rejected' ? ' with edits' : ''}.</span></div>}
      </div> : <div className="review-detail"><div className="placeholder-panel">
        <span className={`icon-box ${tab === 'pending' ? 'success' : ''}`}><Icon name={tab === 'pending' ? 'circleCheck' : 'history'} size={22}/></span>
        <h2>{tab === 'pending' ? 'You’re all caught up' : 'No reviewed findings'}</h2>
        <p>{tab === 'pending' ? 'Every AI finding has been signed off. Switch to the Reviewed tab to revisit past decisions.' : 'Decisions you make in the Pending tab will be listed here with their outcome.'}</p>
        <button className="secondary" onClick={() => switchTab(tab === 'pending' ? 'reviewed' : 'pending')}>{tab === 'pending' ? 'View reviewed findings' : 'Back to pending'}</button>
      </div></div>}
    </div>}
  </>
}
