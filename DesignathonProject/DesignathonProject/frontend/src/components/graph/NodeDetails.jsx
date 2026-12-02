import Badge from '../Badge'
import LoadState from '../LoadState'
import { useGraphNode } from '../../hooks/useGraphNode'
import { displayValue, propertyName, styleOf } from '../../api/mappers/graph'

const HIDDEN_PROPERTIES = ['id']

// Everything stored on one graph node, and the nodes it is connected to (click one to move there).
export default function NodeDetails({ id, onSelect }) {
  const query = useGraphNode(id)
  if (!query.data) return <LoadState queries={[query]} label="Loading node…"/>

  const { node, neighbours } = query.data
  const style = styleOf(node.label)
  const properties = Object.entries(node.properties).filter(([key]) => !HIDDEN_PROPERTIES.includes(key))
  const groups = neighbours.reduce((all, item) => {
    const key = `${item.type}|${item.direction}`
    all[key] = [...(all[key] || []), item]
    return all
  }, {})

  return <div className="graph-detail">
    <div className="graph-detail-head">
      <span className="graph-dot" style={{ background: style.color }}/>
      <div><small>{style.name === node.label ? node.label : `${node.label} · ${style.name}`}</small><h3>{node.title}</h3><code>{node.id}</code></div>
    </div>
    <h4>Properties</h4>
    <dl className="graph-props">
      {properties.map(([key, value]) => <div key={key}><dt>{propertyName(key)}</dt><dd>{displayValue(value)}</dd></div>)}
      <div><dt>Embedding</dt><dd>{node.embedded ? `${node.dimensions}-dimension vector stored` : 'Not embedded'}</dd></div>
    </dl>
    <h4>Connections · {neighbours.length}</h4>
    {Object.entries(groups).map(([key, items]) => {
      const [type, direction] = key.split('|')
      return <div className="graph-links" key={key}>
        <span><Badge>{type}</Badge><small>{direction === 'out' ? 'to' : 'from'} {items.length}</small></span>
        {items.map(item => <button key={item.node.id} className="graph-link" onClick={() => onSelect(item.node.id)} title={item.node.title}>
          <i style={{ background: styleOf(item.node.label).color }}/><b>{item.node.title}</b><small>{item.node.id}</small>
        </button>)}
      </div>
    })}
    {!neighbours.length && <p className="graph-empty">This node has no connections.</p>}
  </div>
}
