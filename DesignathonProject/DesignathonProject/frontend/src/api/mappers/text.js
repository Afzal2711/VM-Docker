export const capitalize = text => (text ? text[0].toUpperCase() + text.slice(1) : '')

export const replaceAll = (text, from, to) => text.split(from).join(to)

// "Policy > 3 Section > 3.1 Title" -> "3.1 Title"
export const lastCrumb = breadcrumb => (breadcrumb ? breadcrumb.split(' > ').pop() : '')

export const firstCrumb = breadcrumb => (breadcrumb ? breadcrumb.split(' > ')[0] : '')

// "CERT-In_Directions_70B.pdf" -> "CERT-In Directions 70B"
export function titleFromFileName(fileName) {
  const dot = fileName.lastIndexOf('.')
  const stem = dot > 0 ? fileName.slice(0, dot) : fileName
  return replaceAll(stem, '_', ' ').trim()
}

// Backend timestamps are UTC ISO strings; this returns the local calendar date as YYYY-MM-DD.
export function localIsoDate(timestamp) {
  const date = new Date(timestamp)
  const pad = n => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
