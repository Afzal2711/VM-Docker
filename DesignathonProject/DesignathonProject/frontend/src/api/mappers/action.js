import { daysUntil } from '../../utils/dates'
import { isoLabel } from './circular'
import { regulatorCode } from './regulator'
import { capitalize } from './text'

export const ACTION_STATUS_LABELS = {
  open: 'Assigned',
  in_progress: 'In progress',
  submitted: 'Submitted for verification',
  done: 'Verified closed',
  cancelled: 'Cancelled',
}

export const ACTION_NEXT_STATUS = { open: 'in_progress' }

export const ACTION_STAGES = ['open', 'in_progress', 'submitted', 'done']

export const isApprovedReview = reviewStatus => reviewStatus === 'approved' || reviewStatus === 'edited'

export function toAction(a) {
  return {
    ref: a.code,
    title: a.title,
    action: a.description,
    actionType: a.action_type,
    findingCodes: a.obligation_codes,
    owner: a.owner?.name || 'Owner being assigned',
    ownerId: a.owner_id,
    severity: capitalize(a.priority),
    due: isoLabel(a.due_date),
    dueIso: a.due_date,
    days: a.due_date ? daysUntil(isoLabel(a.due_date)) : null,
    dueBasis: a.due_date_basis,
    regulator: regulatorCode(a.circular?.issuer),
    circularNo: a.circular?.circular_no || a.circular?.file_name,
    circularId: a.circular?.id,
    clause: a.obligation_codes.join(', '),
    stage: a.status,
    status: ACTION_STATUS_LABELS[a.status] || a.status,
    approved: isApprovedReview(a.review_status),
    reviewStatus: a.review_status,
    acceptance: a.acceptance_criteria,
    policyUpdates: a.policy_updates || [],
    policyUpdate: a.submitted_policy_updates?.[0]?.proposed_text || a.policy_updates?.[0]?.proposed_text || null,
    completionNotes: a.completion_notes || '',
    submittedPolicyUpdates: a.submitted_policy_updates || [],
    verificationComment: a.verification_comment || '',
    verifiedBy: a.verified_by,
    verifiedAt: a.verified_at,
  }
}
