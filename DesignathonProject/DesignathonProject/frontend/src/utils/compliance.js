// Where a finding stands:
//   pending  - waiting for an officer decision
//   open     - approved, and its action has not been verified closed yet
//   closed   - its action was verified closed
//   rejected - an officer rejected it, so no action is needed
export function findingState(finding, actions) {
  if (finding.status === 'Pending review') return 'pending'
  if (finding.status === 'Rejected') return 'rejected'
  const action = actions.find(a => a.findingCodes.includes(finding.code))
  return action?.status === 'Verified closed' ? 'closed' : 'open'
}

// Open gaps still need work: not yet decided or not yet closed, and not already covered.
export function openGaps(findings, actions) {
  return findings.filter(f => f.coverage !== 'Covered' && ['pending', 'open'].includes(findingState(f, actions)))
}

// Gaps still open across every regulation, and how many of them still wait for an officer decision.
export function obligationCounts(findings, actions) {
  const open = openGaps(findings, actions)
  return { open: open.length, awaiting: open.filter(f => f.status === 'Pending review').length }
}

// Actions whose due date has passed and that are not yet verified closed.
export function overdueActions(actions) {
  return actions.filter(a => a.status !== 'Verified closed' && a.days !== null && a.days < 0)
}

export function severityCounts(findings) {
  const counts = { critical: 0, high: 0, medium: 0, low: 0 }
  findings.forEach(f => { counts[f.severity.toLowerCase()] = (counts[f.severity.toLowerCase()] || 0) + 1 })
  return counts
}

// Systems ranked by how many open gaps touch them, most exposed first.
export function systemExposure(findings) {
  const counts = {}
  findings.forEach(f => f.systems.forEach(s => { counts[s] = (counts[s] || 0) + 1 }))
  return Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
}
