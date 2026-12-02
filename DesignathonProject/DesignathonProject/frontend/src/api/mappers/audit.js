import { initialsOf } from '../../utils/hooks'
import { localIsoDate } from './text'

export const SYSTEM_ACTOR = 'Aegis AI'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const pad = n => String(n).padStart(2, '0')

export function whenLabel(timestamp) {
  const date = new Date(timestamp)
  const time = `${pad(date.getHours())}:${pad(date.getMinutes())}`
  const yesterday = new Date()
  yesterday.setDate(yesterday.getDate() - 1)
  const day = localIsoDate(timestamp)
  if (day === localIsoDate(new Date())) return `Today, ${time}`
  if (day === localIsoDate(yesterday)) return `Yesterday, ${time}`
  return `${pad(date.getDate())} ${MONTHS[date.getMonth()]} ${date.getFullYear()}, ${time}`
}

export function toAuditRow(event) {
  return {
    id: event.id,
    time: whenLabel(event.created_at),
    timestamp: event.created_at,
    person: event.actor,
    initials: event.actor === SYSTEM_ACTOR ? 'AI' : initialsOf(event.actor),
    action: event.action,
    target: event.target,
    detail: event.detail || '',
    circularId: event.circular_id,
  }
}
