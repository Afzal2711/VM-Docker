// Turns the graph API's nodes and relationships into what the Neo4j Visualization Library (NVL) draws.

export const LABEL_STYLE = {
  Organization: { color: '#2f2a55', name: 'Organization' },
  PolicyDomain: { color: '#8c7de6', name: 'Policy domains' },
  Policy: { color: '#6a58d6', name: 'Policies' },
  PolicySection: { color: '#b3a8f2', name: 'Policy sections' },
  Control: { color: '#2f9e6d', name: 'Controls' },
  System: { color: '#e0a030', name: 'Systems' },
  Owner: { color: '#d9628b', name: 'Owners' },
}

const FALLBACK_STYLE = { color: '#8a8d99', name: 'Other' }
const DIMMED = '#d7d8df'
const LINK = '#b9b5d6'
const LINK_ACTIVE = '#6a58d6'
const MAX_CAPTION = 26
// Every node is drawn the same size, whatever it is, so the graph reads evenly.
const NODE_SIZE = 30
const SCHEMA_NODE_SIZE = 44

const touches = (rel, id) => Boolean(id) && (rel.source === id || rel.target === id)

export const styleOf = label => LABEL_STYLE[label] || { ...FALLBACK_STYLE, name: label }

const shorten = text => (text.length > MAX_CAPTION ? `${text.slice(0, MAX_CAPTION - 1)}…` : text)

// The knowledge graph's own nodes. `selectedId` is highlighted together with the links touching it.
export function toDataGraph(nodes, relationships, selectedId) {
  return {
    nodes: nodes.map(node => ({
      id: node.id,
      caption: shorten(node.title || node.id),
      color: styleOf(node.label).color,
      size: NODE_SIZE,
      selected: node.id === selectedId,
    })),
    rels: relationships.map(rel => ({
      id: `${rel.type}|${rel.source}|${rel.target}`,
      from: rel.source,
      to: rel.target,
      // Only the links of the selected node are named, so a large graph stays readable.
      ...(touches(rel, selectedId) ? { caption: rel.type, color: LINK_ACTIVE, width: 3 } : { color: selectedId ? DIMMED : LINK, width: 1.5 }),
    })),
  }
}

// The graph's schema: one node per label, one link per relationship type between labels.
export function toSchemaGraph(schema, selectedKey) {
  return {
    nodes: schema.nodes.map(node => ({
      id: node.key,
      caption: `${node.label} (${node.count})`,
      color: styleOf(node.label).color,
      size: SCHEMA_NODE_SIZE,
      selected: node.key === selectedKey,
    })),
    rels: schema.relationships.map((rel, index) => ({
      id: `schema-${index}`,
      from: rel.source,
      to: rel.target,
      caption: rel.type,
      color: LINK,
      width: 2,
    })),
  }
}

// A property value as readable text: lists are joined, booleans become Yes/No.
export function displayValue(value) {
  if (value === null || value === undefined || value === '') return '—'
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return String(value)
}

// "policy_id" -> "Policy id"
export function propertyName(key) {
  const text = key.split('_').join(' ')
  return text[0].toUpperCase() + text.slice(1)
}
