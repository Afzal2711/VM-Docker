import Badge from '../Badge'
import { displayValue, styleOf } from '../../api/mappers/graph'

// One label of the graph schema: how many nodes it has, its indexes and constraints, and how it is connected.
export default function SchemaDetails({ node, schema, onShowNodes }) {
  const style = styleOf(node.label)
  const labelOf = key => schema.nodes.find(item => item.key === key)?.label || key
  const outgoing = schema.relationships.filter(rel => rel.source === node.key)
  const incoming = schema.relationships.filter(rel => rel.target === node.key && rel.source !== node.key)

  return <div className="graph-detail">
    <div className="graph-detail-head">
      <span className="graph-dot" style={{ background: style.color }}/>
      <div><small>Node label</small><h3>{node.label}</h3><code>{node.count} node{node.count === 1 ? '' : 's'}</code></div>
    </div>
    <dl className="graph-props">
      <div><dt>Indexes</dt><dd>{node.indexes.length ? displayValue(node.indexes) : 'None reported'}</dd></div>
      <div><dt>Constraints</dt><dd>{node.constraints.length ? displayValue(node.constraints) : 'None reported'}</dd></div>
    </dl>
    <h4>Relationships</h4>
    {[...outgoing.map(rel => ({ rel, text: `→ ${labelOf(rel.target)}` })), ...incoming.map(rel => ({ rel, text: `← ${labelOf(rel.source)}` }))].map(({ rel, text }, index) =>
      <div className="graph-links" key={`${rel.type}-${index}`}><span><Badge>{rel.type}</Badge><small>{text} · {rel.count}</small></span></div>)}
    {!outgoing.length && !incoming.length && <p className="graph-empty">No relationships reported for this label.</p>}
    <button className="secondary graph-show" onClick={onShowNodes}>Show these {node.count} nodes</button>
  </div>
}
