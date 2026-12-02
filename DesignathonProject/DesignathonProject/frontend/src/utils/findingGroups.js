// Ordering, filtering and grouping of review findings: most critical first, grouped under the regulation they come from.

export const SEVERITIES = ['Critical', 'High', 'Medium', 'Low']

const rank = severity => {
  const index = SEVERITIES.indexOf(severity)
  return index === -1 ? SEVERITIES.length : index
}

// Nearest deadline first; findings without a deadline go last.
const urgency = days => (days === null || days === undefined ? Number.MAX_SAFE_INTEGER : days)

export function compareFindings(a, b) {
  return rank(a.severity) - rank(b.severity)
    || urgency(a.days) - urgency(b.days)
    || b.confidence - a.confidence
    || a.title.localeCompare(b.title)
}

export function searchFindings(findings, query) {
  const needle = query.trim().toLowerCase()
  if (!needle) return findings
  return findings.filter(f => `${f.title} ${f.regulator} ${f.circular} ${f.clause} ${f.owner} ${f.code}`.toLowerCase().includes(needle))
}

// How many findings sit at each severity, for the filter chips.
export function severityCounts(findings) {
  const counts = Object.fromEntries(SEVERITIES.map(level => [level, 0]))
  for (const f of findings) if (f.severity in counts) counts[f.severity] += 1
  return counts
}

// One group per regulation document, most severe group first. Each group lists its findings most critical first
// and carries its own severity counts. `severity` of null keeps every level.
export function groupByRegulation(findings, severity = null) {
  const groups = new Map()
  for (const f of [...findings].filter(f => !severity || f.severity === severity).sort(compareFindings)) {
    if (!groups.has(f.circularId)) {
      groups.set(f.circularId, { id: f.circularId, title: f.circular, regulator: f.regulator, circularNo: f.circularNo, findings: [] })
    }
    groups.get(f.circularId).findings.push(f)
  }
  return [...groups.values()]
    .map(group => ({ ...group, counts: severityCounts(group.findings) }))
    .sort((a, b) => compareFindings(a.findings[0], b.findings[0]) || a.title.localeCompare(b.title))
}
