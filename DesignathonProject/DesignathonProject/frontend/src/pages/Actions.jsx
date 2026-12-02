import { useEffect, useRef, useState } from 'react'
import Icon from '../components/Icon'
import Badge from '../components/Badge'
import Topbar from '../components/Topbar'
import LoadState from '../components/LoadState'
import { useApp } from '../context/AppContext'
import { useActions } from '../hooks/useActions'
import { useSubmitAction, useVerifyAction } from '../hooks/useActionWorkflow'
import { useUpdateAction } from '../hooks/useUpdateAction'
import { useActionObligations } from '../hooks/useActionObligations'
import { usePolicySection } from '../hooks/usePolicySection'
import { useViewPolicySource } from '../hooks/useViewPolicySource'
import { useViewActionRegulationSource } from '../hooks/useViewActionRegulationSource'
import { ACTION_NEXT_STATUS, ACTION_STAGES, ACTION_STATUS_LABELS } from '../api/mappers/action'
import { downloadCsv } from '../utils/downloadCsv'
import { initialsOf } from '../utils/hooks'

const TONE = { open: 'info', in_progress: 'warning', submitted: 'info', done: 'success' }
const TILE_LABEL = { open: 'Assigned', in_progress: 'In progress', submitted: 'Awaiting verification', done: 'Closed' }

function useActionSourcePanel(onSourceError) {
  const [document, setDocument] = useState(null)
  const [loading, setLoading] = useState(false)
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState('')
  const sourceUrl = useRef(null)

  useEffect(() => () => {
    if (sourceUrl.current) URL.revokeObjectURL(sourceUrl.current)
  }, [])

  const begin = () => {
    if (sourceUrl.current) URL.revokeObjectURL(sourceUrl.current)
    sourceUrl.current = null
    setDocument(null)
    setVisible(true)
    setError('')
    setLoading(true)
  }
  const show = source => {
    if (sourceUrl.current) URL.revokeObjectURL(sourceUrl.current)
    sourceUrl.current = source.url
    setDocument(source)
  }
  const fail = sourceError => {
    setLoading(false)
    setError(sourceError.message)
    onSourceError(sourceError)
  }

  return { document, loading, visible, error, begin, show, fail, finish: () => setLoading(false) }
}

function ActionRegulationEvidence({ action, sourcePanel }) {
  const obligationsQuery = useActionObligations(action.ref)
  const regulationSource = useViewActionRegulationSource()
  const obligations = (obligationsQuery.data || []).filter(obligation => (action.findingCodes || []).includes(obligation.code))

  return <section className="action-source-section">
    <h3>Check the source regulation</h3>
    <p>Compare the extracted requirement with the original circular before editing the handbook wording.</p>
    {obligationsQuery.isLoading && <p className="action-source-status">Loading extracted obligations…</p>}
    {obligationsQuery.isError && <p className="action-source-error" role="alert">Could not load the extracted obligations: {obligationsQuery.error.message}</p>}
    {!obligationsQuery.isLoading && !obligationsQuery.isError && obligations.map(obligation => <article className="action-obligation-source" key={obligation.code}>
      <div className="action-policy-title"><b>{obligation.code} · {obligation.clause_ref}</b><small>{obligation.quote_verified ? 'Citation verified' : 'Citation not verified'}</small></div>
      <p className="action-obligation-text">{obligation.text}</p>
      {obligation.citation && <blockquote>“{obligation.citation}”</blockquote>}
      <button
        type="button"
        className="text-btn"
        disabled={regulationSource.isPending}
        onClick={() => {
          sourcePanel.begin()
          regulationSource.view({
            actionCode: action.ref,
            page: obligation.source_page,
            fileName: action.circularNo || 'regulation.pdf',
          }, {
            onError: sourcePanel.fail,
            onSuccess: sourcePanel.show,
            onSettled: sourcePanel.finish,
          })
        }}
      >
        <Icon name="external" size={14}/> {regulationSource.isPending ? 'Loading regulation…' : 'View source extract'}
      </button>
    </article>)}
    {!obligationsQuery.isLoading && !obligationsQuery.isError && !obligations.length && <p className="action-source-status">No extracted obligation records were found for this action.</p>}
  </section>
}

function PolicyRevisionEditor({ action, update, value, onChange, sourcePanel, reviewing = false }) {
  const sectionQuery = usePolicySection(action.ref, update.section_id)
  const handbookSource = useViewPolicySource()
  const currentText = sectionQuery.data?.text ?? update.current_text

  return <section className="action-policy-section" key={update.section_id}>
    <div className="action-policy-title"><b>{update.title || update.section_id}</b><small>{update.section_id}{update.section_no ? ` · Section ${update.section_no}` : ''}</small></div>
    <div className="action-policy-current">
      <b>Current approved wording{sectionQuery.data ? ' · live policy graph' : ''}</b>
      {sectionQuery.isLoading && <p>Loading the current handbook section…</p>}
      {sectionQuery.isError && <p className="action-source-error" role="alert">Could not load the live handbook section: {sectionQuery.error.message}. Showing the wording captured when this action was drafted.</p>}
      <p>{currentText || 'No current wording was recorded for this section.'}</p>
    </div>
    {sectionQuery.data?.source_available
      ? <button
          type="button"
          className="text-btn"
          disabled={handbookSource.isPending}
          onClick={() => {
            sourcePanel.begin()
            handbookSource.view(
              { actionCode: action.ref, sectionId: update.section_id },
              {
              onError: sourcePanel.fail,
              onSuccess: sourcePanel.show,
              onSettled: sourcePanel.finish,
              },
            )
          }}
        >
          <Icon name="external" size={14}/> {handbookSource.isPending ? 'Loading handbook…' : `View handbook section${sectionQuery.data.page ? ` · page ${sectionQuery.data.page}` : ''}`}
        </button>
      : sectionQuery.data && <p className="action-source-error">The live policy text is available, but the original handbook PDF is not.</p>}
    {sectionQuery.data && !sectionQuery.data.page && sectionQuery.data.source_available && <small className="action-policy-note">The section page could not be located automatically; use the PDF viewer’s search.</small>}
    {reviewing
      ? <div className="action-policy-current proposed"><b>Submitted wording</b><p>{value || 'No revised wording was submitted.'}</p></div>
      : <><label htmlFor={`proposed-policy-${update.section_id}`}>Your proposed wording</label><textarea id={`proposed-policy-${update.section_id}`} value={value} onChange={event => onChange(event.target.value)} rows={6}/></>}
    {update.change_note && <small className="action-policy-note">{update.change_note}</small>}
  </section>
}

function ActionSourceViewer({ document, loading, error }) {
  return <aside className="action-source-viewer">
    <div className="action-source-viewer-head">
      <div><b>{document?.kind === 'handbook' ? 'Company handbook' : 'Regulation source'}</b><small>{document ? `${document.fileName}${document.page ? ` · page ${document.page}` : ''}` : 'Original PDF preview'}</small></div>
      {loading && <span className="spinner" aria-label="Loading source document"/>}
    </div>
    {error && <p className="action-source-viewer-error" role="alert">{error}</p>}
    {document
      ? <iframe title={document.title} src={`${document.url}${document.page ? `#page=${document.page}` : ''}`}/>
      : !error && <div className="action-source-viewer-empty"><Icon name="file" size={25}/><b>Loading source document</b><p>The selected PDF will appear here at the relevant page.</p></div>}
  </aside>
}

function ActionWorkDialog({ action, pending, onClose, onSubmit, onSourceError }) {
  const submitted = new Map(action.submittedPolicyUpdates.map(update => [update.section_id, update.proposed_text]))
  const [completionNotes, setCompletionNotes] = useState(action.completionNotes)
  const [policyTexts, setPolicyTexts] = useState(() => Object.fromEntries(
    action.policyUpdates.map(update => [
      update.section_id,
      submitted.get(update.section_id) ?? update.proposed_text ?? '',
    ]),
  ))
  const [error, setError] = useState('')
  const sourcePanel = useActionSourcePanel(onSourceError)

  const submit = event => {
    event.preventDefault()
    if (!completionNotes.trim()) {
      setError('Describe the work you completed before submitting.')
      return
    }
    if (action.policyUpdates.some(update => !policyTexts[update.section_id]?.trim())) {
      setError('Add proposed text for every policy section in this action.')
      return
    }
    setError('')
    onSubmit({
      completionNotes,
      policyUpdates: action.policyUpdates.map(update => ({
        section_id: update.section_id,
        proposed_text: policyTexts[update.section_id],
      })),
    })
  }

  return <div className="action-workspace-backdrop">
    <div className="action-workspace" role="dialog" aria-modal="true" aria-labelledby="action-work-title">
    <form className="action-workspace-form" onSubmit={submit}>
      <div className="modal-head"><div><h2 id="action-work-title">Submit work for verification</h2><p>{action.ref} · {action.title}</p></div><button type="button" className="icon-button" onClick={onClose} disabled={pending} aria-label="Close"><Icon name="close"/></button></div>
      <div className={`action-workspace-grid ${sourcePanel.visible ? 'source-open' : ''}`}>
      <div className="action-dialog-body">
        <p className="action-dialog-intro">Describe what you changed. Compliance will review your submission before it is marked complete.</p>
        <label htmlFor="completion-notes">Completed work and evidence</label>
        <textarea id="completion-notes" value={completionNotes} onChange={event => setCompletionNotes(event.target.value)} rows={4} maxLength={10000} placeholder="Summarize the changes made and how they meet the acceptance criteria."/>
        <ActionRegulationEvidence action={action} sourcePanel={sourcePanel}/>
        {action.policyUpdates.length ? <>
          <h3>Compare with the live company handbook</h3>
          <p className="action-dialog-intro">The current text below comes from the active policy graph. Open the original handbook PDF to check the section in context; approved Aegis revisions update the active graph, not this source copy.</p>
          {action.policyUpdates.map(update => <PolicyRevisionEditor
            action={action}
            update={update}
            value={policyTexts[update.section_id] || ''}
            onChange={value => setPolicyTexts(all => ({ ...all, [update.section_id]: value }))}
            sourcePanel={sourcePanel}
            key={update.section_id}
          />)}
        </> : <div className="action-dialog-note">This action has no drafted policy section. Compliance will verify the completion notes.</div>}
        {action.verificationComment && <div className="action-feedback"><b>Compliance requested changes</b><p>{action.verificationComment}</p></div>}
        {error && <p className="field-error" role="alert">{error}</p>}
      </div>
      {sourcePanel.visible && <ActionSourceViewer
        document={sourcePanel.document}
        loading={sourcePanel.loading}
        error={sourcePanel.error}
      />}
      </div>
      <div className="modal-actions"><button type="button" className="secondary" onClick={onClose} disabled={pending}>Cancel</button><button type="submit" className="primary" disabled={pending}>{pending ? 'Submitting…' : 'Submit for verification'}</button></div>
    </form>
    </div>
  </div>
}

function ActionVerificationDialog({ action, pending, onClose, onVerify, onSourceError }) {
  const [comment, setComment] = useState('')
  const submitted = new Map(action.submittedPolicyUpdates.map(update => [update.section_id, update.proposed_text]))
  const sourcePanel = useActionSourcePanel(onSourceError)

  const verify = decision => {
    onVerify(decision, comment.trim() || null)
  }

  return <div className="action-workspace-backdrop">
    <div className="action-workspace" role="dialog" aria-modal="true" aria-labelledby="action-verify-title">
      <div className="modal-head"><div><h2 id="action-verify-title">Verify submitted work</h2><p>{action.ref} · {action.title} · Submitted by {action.owner}</p></div><button className="icon-button" onClick={onClose} disabled={pending} aria-label="Close"><Icon name="close"/></button></div>
      <div className={`action-workspace-grid ${sourcePanel.visible ? 'source-open' : ''}`}>
      <div className="action-dialog-body">
        <section className="action-submission-notes"><b>Owner's completion notes</b><p>{action.completionNotes || 'No completion notes were submitted.'}</p></section>
        {action.verificationComment && <div className="action-feedback"><b>Previous compliance feedback</b><p>{action.verificationComment}</p></div>}
        <ActionRegulationEvidence action={action} sourcePanel={sourcePanel}/>
        {action.policyUpdates.length ? <>
          <h3>Compare with the live company handbook</h3>
          <p className="action-dialog-intro">Review the active policy section against the submitted change before approving it.</p>
          {action.policyUpdates.map(update => <PolicyRevisionEditor
            action={action}
            update={update}
            value={submitted.get(update.section_id) || ''}
            sourcePanel={sourcePanel}
            reviewing
            key={update.section_id}
          />)}
        </> : <div className="action-dialog-note">No policy text changes were included in this submission.</div>}
        <label htmlFor="verification-comment">Compliance review comment <span>· optional</span></label>
        <textarea id="verification-comment" value={comment} onChange={event => setComment(event.target.value)} rows={3} maxLength={10000} placeholder="Add guidance for the owner if changes are needed."/>
        <p className="action-dialog-hint">Requesting changes returns this action to {action.owner} as in-progress work. A comment is optional, but can guide the rework.</p>
        {action.policyUpdates.length > 0 && <p className="action-dialog-hint">Approving publishes the submitted wording to the active company policy graph and refreshes its search embedding.</p>}
      </div>
      {sourcePanel.visible && <ActionSourceViewer
        document={sourcePanel.document}
        loading={sourcePanel.loading}
        error={sourcePanel.error}
      />}
      </div>
      <div className="modal-actions action-verification-actions">
        <button type="button" className="secondary" onClick={onClose} disabled={pending}>Cancel</button>
        <button type="button" className="danger-outline" onClick={() => verify('changes_requested')} disabled={pending}>Request changes & return to owner</button>
        <button type="button" className="primary" onClick={() => verify('approved')} disabled={pending}>{pending ? 'Saving…' : action.policyUpdates.length ? 'Approve & update policy' : 'Approve and close'}</button>
      </div>
    </div>
  </div>
}

export default function Actions() {
  const { notify, role } = useApp()
  const isActionOwner = role === 'action_owner'
  const isOfficer = role === 'officer'
  const actionsQuery = useActions()
  const updateAction = useUpdateAction()
  const submitAction = useSubmitAction()
  const verifyAction = useVerifyAction()
  const actions = actionsQuery.data || []
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('All')
  const [working, setWorking] = useState(null)
  const [verifying, setVerifying] = useState(null)
  const [expandedActions, setExpandedActions] = useState({})
  const count = stage => actions.filter(action => action.stage === stage).length
  const shown = actions.filter(action => (
    (filter === 'All' || action.stage === filter)
    && `${action.title} ${action.action} ${action.owner} ${action.ref} ${action.regulator} ${action.completionNotes}`.toLowerCase().includes(query.toLowerCase())
  ))

  const canAct = action => isActionOwner
    ? action.stage === 'open' || action.stage === 'in_progress'
    : isOfficer && action.stage === 'submitted'
  const buttonLabel = action => {
    if (isActionOwner && action.stage === 'open') return 'Start work'
    if (isActionOwner && action.stage === 'in_progress') return 'Add work details and submit'
    if (isActionOwner && action.stage === 'submitted') return 'Awaiting compliance verification'
    if (isOfficer && action.stage === 'submitted') return 'Review submitted work'
    if (action.stage === 'done') return 'Action closed'
    return 'Waiting for the action owner'
  }

  const advance = action => {
    if (isActionOwner && action.stage === 'open') {
      updateAction.mutate({ code: action.ref, status: ACTION_NEXT_STATUS.open }, {
        onSuccess: () => notify(`${action.ref} is now in progress.`),
        onError: error => notify(error.message, 'error'),
      })
    } else if (isActionOwner && action.stage === 'in_progress') {
      setWorking(action)
    } else if (isOfficer && action.stage === 'submitted') {
      setVerifying(action)
    }
  }

  const submitWork = submission => {
    submitAction.mutate({ code: working.ref, ...submission }, {
      onSuccess: () => { setWorking(null); notify(`${working.ref} was submitted for compliance verification.`) },
      onError: error => notify(error.message, 'error'),
    })
  }

  const verifyWork = (decision, comment) => {
    verifyAction.mutate({ code: verifying.ref, decision, comment }, {
      onSuccess: () => {
        const reference = verifying.ref
        setVerifying(null)
        notify(decision === 'approved' ? `${reference} was verified${verifying.policyUpdates.length ? ' and the policy was updated' : ''}.` : `${reference} was returned to its owner for changes.`)
      },
      onError: error => notify(error.message, 'error'),
    })
  }

  const toggleActionDetails = code => {
    setExpandedActions(current => ({ ...current, [code]: !current[code] }))
  }

  return <>
    <Topbar title={isActionOwner ? 'My assigned actions' : 'Actions'} subtitle={isActionOwner ? 'Progress your assigned work and submit it for compliance verification.' : 'Review submitted work and track remediation through verification.'} action={<button className="secondary" onClick={() => downloadCsv('aegis-actions.csv', [['Reference', 'Action', 'Description', 'Owner', 'Severity', 'Due', 'Status'], ...shown.map(action => [action.ref, action.title, action.action, action.owner, action.severity, action.due, action.status])])}><Icon name="download" size={16}/> Export actions</button>}/>
    <div className="page-content">
      <div className="action-stats">
        {ACTION_STAGES.map(stage => <button key={stage} className={`stat-tile ${filter === stage ? 'active' : ''}`} onClick={() => setFilter(filter === stage ? 'All' : stage)} aria-pressed={filter === stage}><b>{count(stage)}</b><span>{TILE_LABEL[stage]}</span></button>)}
      </div>
      <div className="toolbar"><div className="search-box"><Icon name="search" size={17}/><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search actions..."/></div><div className="select-button"><Icon name="filter" size={16}/><select value={filter} onChange={event => setFilter(event.target.value)} aria-label="Filter by status"><option value="All">All</option>{ACTION_STAGES.map(stage => <option key={stage} value={stage}>{ACTION_STATUS_LABELS[stage]}</option>)}</select></div><span className="result-count">{shown.length} action{shown.length === 1 ? '' : 's'}</span></div>
      {actionsQuery.data ? <div className="table-panel">
        <div className="table-head actions"><span>ACTION</span><span>SEVERITY</span><span>DUE DATE</span><span>OWNER</span><span>STATUS</span><span></span></div>
        {shown.map(action => <div className="table-row actions" key={action.ref}>
          <div>
            <div className="action-title-row"><b>{action.title}</b><button type="button" className={`action-expand-button ${expandedActions[action.ref] ? 'expanded' : ''}`} onClick={() => toggleActionDetails(action.ref)} aria-expanded={Boolean(expandedActions[action.ref])} aria-label={`${expandedActions[action.ref] ? 'Hide' : 'Show'} details for ${action.title}`} title={expandedActions[action.ref] ? 'Hide action details' : 'Show action details'}><Icon name="down" size={14}/></button></div>
            {expandedActions[action.ref] && <div className="action-expanded-details">
              <small className="action-reference">{action.ref} · {action.regulator} · {action.clause}</small>
              {action.action && <p className="action-desc">{action.action}</p>}
              {action.policyUpdate && <div className="policy-callout" title={action.policyUpdate}><span className="policy-callout-label"><Icon name="sparkle" size={11}/>{action.stage === 'done' ? 'Approved policy update' : action.stage === 'submitted' ? 'Submitted policy update' : action.verificationComment ? 'Previously submitted policy update' : 'Proposed policy update'}</span><p>{action.policyUpdate}</p></div>}
              {action.completionNotes && <div className="action-completion"><b>Owner's completion notes</b><p>{action.completionNotes}</p></div>}
              {isActionOwner && action.verificationComment && <div className="action-feedback"><b>Compliance requested changes{action.verifiedBy ? ` · ${action.verifiedBy}` : ''}</b><p>{action.verificationComment}</p></div>}
            </div>}
          </div>
          <Badge tone={action.severity.toLowerCase()}>{action.severity}</Badge><span title={action.dueBasis}>{action.due}</span>
          <div className="owner"><span className="avatar">{initialsOf(action.owner)}</span><b>{action.owner}</b></div>
          <Badge tone={TONE[action.stage]}>{action.status}</Badge>
          <button className="icon-button small" onClick={() => advance(action)} disabled={!canAct(action) || updateAction.isPending || submitAction.isPending || verifyAction.isPending} title={buttonLabel(action)} aria-label={buttonLabel(action)}><Icon name={isOfficer ? 'fileCheck' : action.stage === 'in_progress' ? 'edit' : 'arrow'}/></button>
        </div>)}
        {!shown.length && <div className="empty"><span className="icon-box"><Icon name="search"/></span><b>{actions.length ? 'No matching actions' : isActionOwner ? 'No actions assigned yet' : 'No actions awaiting review'}</b><p>{actions.length ? 'Try a different search or status filter.' : isActionOwner ? 'Actions assigned to you will appear here.' : 'Submitted owner work will appear here for compliance verification.'}</p></div>}
      </div> : <LoadState queries={[actionsQuery]} label="Loading actions…"/>}
    </div>
    {working && <ActionWorkDialog key={working.ref} action={working} pending={submitAction.isPending} onClose={() => setWorking(null)} onSubmit={submitWork} onSourceError={error => notify(error.message, 'error')}/>}
    {verifying && <ActionVerificationDialog key={verifying.ref} action={verifying} pending={verifyAction.isPending} onClose={() => setVerifying(null)} onVerify={verifyWork} onSourceError={error => notify(error.message, 'error')}/>}
  </>
}
