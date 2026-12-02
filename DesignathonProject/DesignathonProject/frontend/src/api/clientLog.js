import { API_BASE_URL } from '../config'

// Uncaught browser errors are sent to the API, which writes them to logs/frontend.log.
const MAX_REPORTS_PER_PAGE = 20
const sent = new Set()

function text(value, limit) {
  const raw = value instanceof Error ? value.message : String(value ?? '')
  return raw.slice(0, limit)
}

export function reportClientError(error, { level = 'error', source } = {}) {
  const message = text(error, 2000) || 'Unknown error'
  const key = `${level}:${message}`
  if (sent.has(key) || sent.size >= MAX_REPORTS_PER_PAGE) return
  sent.add(key)
  const body = {
    level,
    message,
    source: (source || window.location.pathname || '/').slice(0, 300),
    stack: error instanceof Error && error.stack ? error.stack.slice(0, 4000) : undefined,
  }
  try {
    fetch(`${API_BASE_URL}/api/client-logs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      keepalive: true,
    }).catch(() => {})
  } catch {
    // Reporting must never break the page.
  }
}

export function installClientErrorReporting() {
  window.addEventListener('error', event => {
    reportClientError(event.error || event.message, { source: event.filename || undefined })
  })
  window.addEventListener('unhandledrejection', event => {
    reportClientError(event.reason, { source: 'unhandledrejection' })
  })
}

export function resetClientErrorReporting() {
  sent.clear()
}
