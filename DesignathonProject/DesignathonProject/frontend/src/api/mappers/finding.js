import { daysUntil } from '../../utils/dates'
import { isoLabel } from './circular'
import { isApprovedReview } from './action'
import { regulatorCode } from './regulator'
import { capitalize, firstCrumb, lastCrumb } from './text'
import { companyHandling } from './handling'

export const COVERAGE_LABELS = { covered: 'Covered', partially_covered: 'Partial', not_covered: 'Gap' }

// Used only for findings assessed before severity was introduced.
const SEVERITY_BY_COVERAGE = { not_covered: 'high', partially_covered: 'medium', covered: 'low' }

const REVIEW_STATUS_LABELS = { pending: 'Pending review', approved: 'Assigned', edited: 'Assigned', rejected: 'Rejected' }

const DIGITS = '0123456789'

function pageLabel(detail) {
  if (detail.page != null) return `p. ${detail.page}`
  return detail.page_start === detail.page_end ? `p. ${detail.page_start}` : `pp. ${detail.page_start}–${detail.page_end}`
}

// The exact clause an obligation is cited from, e.g. "Clause 3.4.1.1 · p. 5". `detail` is the API's clause_detail.
export function clauseText(ref, detail) {
  if (detail) return `${detail.label} · ${pageLabel(detail)}`
  if (!ref) return 'Clause not identified'
  return DIGITS.includes(ref[0]) || ref[0] === '(' ? `Clause ${ref}` : ref
}

function matchIndex(matches) {
  return new Map(matches.map(m => [m.node_id, m]))
}

function labelled(id, matches, fallback) {
  if (!id) return fallback
  const match = matches.get(id)
  const name = match?.snapshot?.title || match?.snapshot?.name || lastCrumb(match?.title)
  return name ? `${id} · ${name}` : id
}

function pickDraft(updates, sectionIds) {
  if (!updates.length) return null
  const update = updates.find(u => sectionIds.includes(u.section_id)) || updates[0]
  return {
    sectionId: update.section_id,
    section: `${update.section_id} · ${lastCrumb(update.title)}`,
    before: update.current_text,
    after: update.proposed_text,
    note: update.change_note,
  }
}

export function toFinding(f) {
  const a = f.gap_assessment
  const matches = matchIndex(f.matches || [])
  const needsRemediation = a.coverage !== 'covered'
  const liveActions = needsRemediation ? (f.actions || []).filter(item => item.status !== 'cancelled') : []
  const primary = liveActions[0] || null
  const sectionId = a.section_ids[0]
  const controlId = a.control_ids[0]
  const ownerMatch = needsRemediation ? matches.get(a.owner_ids[0]) : null
  const draft = pickDraft(primary?.policy_updates || [], a.section_ids)
  const dueIso = primary?.due_date || null

  return {
    id: f.id,
    code: f.code,
    title: f.topic,
    text: f.text,
    regulator: regulatorCode(f.circular.issuer),
    issuer: f.circular.issuer,
    circularId: f.circular.id,
    circularNo: f.circular.circular_no || f.circular.file_name,
    circular: f.circular.subject || f.circular.file_name,
    clause: clauseText(f.clause_ref, f.clause_detail),
    clauseRef: f.clause_ref,
    clauseLocator: f.clause_detail?.locator || clauseText(f.clause_ref, null),
    clausePath: f.clause_detail?.path || [],
    quote: f.citation,
    quoteVerified: f.quote_verified,
    coverage: COVERAGE_LABELS[a.coverage],
    severity: capitalize(a.severity || SEVERITY_BY_COVERAGE[a.coverage]),
    confidence: Math.round((a.confidence_score ?? 0.5) * 100),
    confidenceLabel: a.confidence,
    summary: a.plain_summary || a.rationale,
    rationale: a.rationale,
    missing: a.missing_requirements,
    evidence: a.evidence.filter(e => e.verified),
    recommended: a.recommended_actions,
    validationNotes: a.validation_notes,
    handling: companyHandling(a, f.matches || [], matches),
    policy: labelled(sectionId, matches, 'No policy section mapped'),
    policyPath: firstCrumb(matches.get(sectionId)?.snapshot?.breadcrumb),
    control: labelled(controlId, matches, 'No control mapped'),
    controlStatus: matches.get(controlId)?.snapshot?.status || null,
    systems: a.system_ids.map(id => matches.get(id)?.snapshot?.name || id),
    owner: needsRemediation ? primary?.owner?.name || ownerMatch?.snapshot?.name || 'Owner being assigned' : 'No action needed',
    ownerId: needsRemediation ? primary?.owner_id || a.owner_ids[0] || null : null,
    actionCode: primary?.code || null,
    actionCodes: liveActions.map(item => item.code),
    actionStage: primary?.status || null,
    action: needsRemediation ? a.action_text ?? primary?.description ?? a.recommended_actions.join(' ') : '',
    actionTitle: primary?.title || null,
    due: dueIso ? isoLabel(dueIso) : null,
    dueIso,
    days: dueIso ? daysUntil(isoLabel(dueIso)) : null,
    draft,
    draftText: needsRemediation ? a.draft_text ?? draft?.after ?? '' : '',
    reviewStatus: a.review_status,
    status: REVIEW_STATUS_LABELS[a.review_status] || a.review_status,
    decision: isApprovedReview(a.review_status) ? 'Approved' : a.review_status === 'rejected' ? 'Rejected' : null,
    edited: a.review_status === 'edited' || a.draft_text != null || a.action_text != null,
    reviewerComment: a.reviewer_comment,
    reviewedBy: a.reviewed_by,
    reviewedAt: a.reviewed_at,
    model: a.model,
  }
}
