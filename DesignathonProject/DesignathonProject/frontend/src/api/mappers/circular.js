import { fromIso } from '../../utils/dates'
import { regulatorCode } from './regulator'
import { localIsoDate, titleFromFileName } from './text'

// Processing stages reported by the backend pipeline, as shown to the user.
export const STAGE_LABELS = {
  queued: 'Queued',
  parsing: 'Reading the PDF',
  structuring: 'Reading the PDF',
  extracting: 'Extracting obligations',
  consolidating: 'Extracting obligations',
  extracted: 'Obligations extracted',
  analysing: 'Mapping to policies & controls',
  analysed: 'Writing the summary',
  planning: 'Drafting the action plan',
  planned: 'Analysis complete',
  failed: 'Processing failed',
}

export const FINISHED_STAGES = ['planned', 'failed']

// Phrases looked for in the reference and subject, first match wins.
const DOCUMENT_TYPES = [
  ['Master Direction', 'Master Direction'],
  ['Master Circular', 'Master Circular'],
  ['Direction', 'Directions'],
  ['Guideline', 'Guidelines'],
  ['Rules', 'Rules'],
  [' Act', 'Act'],
]

function documentType(circular) {
  const text = `${circular.circular_no || ''} ${circular.subject || ''}`
  const match = DOCUMENT_TYPES.find(([marker]) => text.includes(marker))
  return match ? match[1] : 'Circular'
}

export const isoLabel = iso => (iso ? fromIso(iso) : '—')

// Badge tone for a circular's processing status.
export function statusTone(circular) {
  if (circular.failed) return 'critical'
  return circular.processing ? 'info' : 'success'
}

export function toCircular(c) {
  return {
    id: c.id,
    reg: regulatorCode(c.issuer),
    issuer: c.issuer || 'Issuer not identified',
    title: c.subject || titleFromFileName(c.file_name),
    no: c.circular_no || c.file_name,
    fileName: c.file_name,
    pages: c.page_count,
    type: documentType(c),
    date: isoLabel(c.issue_date),
    effective: isoLabel(c.effective_date),
    effectiveIso: c.effective_date,
    added: fromIso(localIsoDate(c.created_at)),
    obligations: c.obligation_count,
    gaps: c.open_gap_count,
    stage: c.status,
    status: STAGE_LABELS[c.status] || c.status,
    processing: !FINISHED_STAGES.includes(c.status),
    failed: c.status === 'failed',
    error: c.error,
    summary: c.plain_summary,
    addressees: c.metadata?.addressees || [],
  }
}
