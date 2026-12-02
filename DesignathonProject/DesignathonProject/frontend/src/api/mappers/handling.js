import { capitalize, firstCrumb, lastCrumb } from './text'

// How the company handles an obligation today, built from what the graph holds about the nodes the analysis
// mapped it to: the policy wording, the control's description and testing, and the systems involved.

const MAX_CANDIDATES = 3
const CANDIDATE_LABELS = ['PolicySection', 'Control', 'System']

const yesNo = value => (value ? 'Yes' : 'No')

// Each kind of node: what to call it, which property holds its description, and the facts worth listing.
const KINDS = {
  PolicySection: {
    kind: 'Policy section',
    icon: 'book',
    name: p => lastCrumb(p.breadcrumb) || p.title || p.id,
    summary: p => firstCrumb(p.breadcrumb),
    text: p => p.text,
    facts: p => [['Where it sits', p.breadcrumb], ['Status', p.status]],
  },
  Control: {
    kind: 'Control',
    icon: 'shield',
    name: p => p.name || p.id,
    summary: p => (p.status ? `Control status: ${p.status}` : null),
    text: p => p.description,
    facts: p => [
      ['Type', capitalize(p.control_type)],
      ['Frequency', capitalize(p.frequency)],
      ['Status', p.status],
      ['Last tested', p.last_tested],
      ['Key control', p.key_control === undefined ? null : yesNo(p.key_control)],
    ],
  },
  System: {
    kind: 'System',
    icon: 'cpu',
    name: p => p.name || p.id,
    summary: p => (p.criticality ? `${capitalize(p.criticality)} criticality system` : null),
    text: p => p.description,
    facts: p => [
      ['Category', capitalize(p.category)],
      ['Criticality', capitalize(p.criticality)],
      ['Hosting', capitalize(p.hosting)],
      ['Holds personal data', p.stores_pii === undefined ? null : yesNo(p.stores_pii)],
    ],
  },
}

function describe(label, id, snapshot, evidence) {
  const kind = KINDS[label]
  const properties = snapshot || { id }
  return {
    id,
    label,
    kind: kind.kind,
    icon: kind.icon,
    name: kind.name(properties),
    summary: kind.summary(properties) || null,
    text: kind.text(properties) || null,
    facts: kind.facts(properties).filter(([, value]) => value !== null && value !== undefined && value !== ''),
    evidence: evidence.filter(item => item.node_id === id).map(item => ({
      property: item.property,
      value: item.value,
      stance: item.stance,
    })),
  }
}

// The nodes the analysis named as covering the obligation, with their stored detail.
function mapped(assessment, matches, evidence) {
  const groups = [['PolicySection', assessment.section_ids], ['Control', assessment.control_ids], ['System', assessment.system_ids]]
  return groups.flatMap(([label, ids]) => ids.map(id => describe(label, id, matches.get(id)?.snapshot, evidence)))
}

// When nothing was mapped, the closest material the search did find, so the officer can see why it was rejected.
function candidates(matchList) {
  return matchList
    .filter(match => CANDIDATE_LABELS.includes(match.node_label))
    .slice(0, MAX_CANDIDATES)
    .map(match => ({ ...describe(match.node_label, match.node_id, match.snapshot, []), score: match.score }))
}

export function companyHandling(assessment, matchList, matches) {
  const evidence = assessment.evidence.filter(item => item.verified)
  const items = mapped(assessment, matches, evidence)
  return { items, closest: items.length ? [] : candidates(matchList) }
}
