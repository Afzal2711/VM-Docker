import { useMemo, useRef, useState } from 'react'
import Icon from '../Icon'
import Badge from '../Badge'
import Portal from '../Portal'
import LoadState from '../LoadState'
import GraphCanvas from './GraphCanvas'
import NodeDetails from './NodeDetails'
import SchemaDetails from './SchemaDetails'
import { useEscape } from '../../utils/hooks'
import { useGraphSchema } from '../../hooks/useGraphSchema'
import { useGraphExplore } from '../../hooks/useGraphExplore'
import { useSyncGraph } from '../../hooks/useSyncGraph'
import { styleOf, toDataGraph, toSchemaGraph } from '../../api/mappers/graph'
import '../../styles/detail.css'
import './graph.css'

const ZOOM_STEP = 1.35
const MAX_SEARCH_RESULTS = 8

function Legend({ labels, hidden, onToggle }) {
  return <div className="graph-legend-row">
    {labels.map(({ label, count }) => <button key={label} className={`legend-chip ${hidden.has(label) ? 'off' : ''}`} onClick={() => onToggle(label)} aria-pressed={!hidden.has(label)} title={hidden.has(label) ? 'Show these nodes' : 'Hide these nodes'}>
      <i style={{ background: styleOf(label).color }}/>{styleOf(label).name}<b>{count}</b>
    </button>)}
  </div>
}

// The administrator's view of the knowledge graph, drawn with the Neo4j Visualization Library: the schema Neo4j
// reports (db.schema.visualization) and the real nodes and relationships, with a details panel for the selection.
export default function GraphExplorer({ onClose, onSynced, onFailed }) {
  useEscape(onClose)
  const canvas = useRef(null)
  const sync = useSyncGraph()
  const [view, setView] = useState('data')
  const [selected, setSelected] = useState(null)
  const [hidden, setHidden] = useState(() => new Set())
  const [query, setQuery] = useState('')
  const schemaQuery = useGraphSchema()
  const dataQuery = useGraphExplore()
  const schema = schemaQuery.data
  const data = dataQuery.data
  const visibleNodes = useMemo(() => (data ? data.nodes.filter(node => !hidden.has(node.label)) : []), [data, hidden])
  const visibleRels = useMemo(() => {
    const ids = new Set(visibleNodes.map(node => node.id))
    return (data?.relationships || []).filter(rel => ids.has(rel.source) && ids.has(rel.target))
  }, [data, visibleNodes])
  const graph = useMemo(() => {
    if (view === 'schema') return schema ? toSchemaGraph(schema, selected) : { nodes: [], rels: [] }
    return toDataGraph(visibleNodes, visibleRels, selected)
  }, [view, schema, visibleNodes, visibleRels, selected])

  const labels = useMemo(() => {
    const counts = new Map()
    ;(data?.nodes || []).forEach(node => counts.set(node.label, (counts.get(node.label) || 0) + 1))
    return [...counts].map(([label, count]) => ({ label, count }))
  }, [data])
  const matches = useMemo(() => {
    const text = query.trim().toLowerCase()
    if (!text || !data) return []
    return data.nodes.filter(node => `${node.title} ${node.id} ${node.label}`.toLowerCase().includes(text)).slice(0, MAX_SEARCH_RESULTS)
  }, [data, query])

  const switchView = next => { setView(next); setSelected(null) }
  const toggleLabel = label => setHidden(current => { const next = new Set(current); if (next.has(label)) next.delete(label); else next.add(label); return next })
  const pick = id => { setSelected(id); setQuery(''); window.setTimeout(() => canvas.current?.fit([id], { maxZoom: 1 }), 0) }
  const showOnly = label => {
    setHidden(new Set(labels.map(item => item.label).filter(item => item !== label)))
    setView('data')
    setSelected(null)
  }
  const run = () => sync.mutate(undefined, { onSuccess: onSynced, onError: onFailed })

  const selectedSchemaNode = view === 'schema' && schema ? schema.nodes.find(node => node.key === selected) : null
  const queries = view === 'schema' ? [schemaQuery] : [dataQuery]
  const ready = view === 'schema' ? Boolean(schema) : Boolean(data)

  return <Portal><div className="modal-backdrop" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <div className="modal graph-explorer" role="dialog" aria-modal="true" aria-label="Organization knowledge graph">
      <div className="modal-head">
        <div>
          <h2>Organization knowledge graph</h2>
          <p>{data ? `${data.total_nodes} nodes · ${data.relationships.length} relationships${data.truncated ? ` (showing ${data.nodes.length})` : ''}` : 'Loading…'}</p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close"><Icon name="close"/></button>
      </div>
      <div className="graph-toolbar">
        <div className="segmented" role="tablist" aria-label="Graph view">
          <button role="tab" aria-selected={view === 'data'} className={view === 'data' ? 'on' : ''} onClick={() => switchView('data')}>Knowledge graph</button>
          <button role="tab" aria-selected={view === 'schema'} className={view === 'schema' ? 'on' : ''} onClick={() => switchView('schema')}>Schema</button>
        </div>
        {view === 'data' && <div className="graph-search">
          <div className="search-box"><Icon name="search" size={15}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Find a node by name or id…" aria-label="Find a node"/></div>
          {matches.length > 0 && <ul className="graph-results">{matches.map(node => <li key={node.id}><button onClick={() => pick(node.id)}><i style={{ background: styleOf(node.label).color }}/><b>{node.title}</b><small>{node.label} · {node.id}</small></button></li>)}</ul>}
        </div>}
        
      </div>
      {view === 'data' && data && <Legend labels={labels} hidden={hidden} onToggle={toggleLabel}/>}
      <div className="graph-body">
        <div className="graph-stage">
          {ready ? <GraphCanvas ref={canvas} nodes={graph.nodes} rels={graph.rels} onNodeClick={setSelected} onCanvasClick={() => setSelected(null)}/> : <LoadState queries={queries} label="Reading the graph…"/>}
          {ready && <div className="zoom-controls" role="group" aria-label="Zoom"><button onClick={() => canvas.current?.zoom(ZOOM_STEP)} aria-label="Zoom in" title="Zoom in">+</button><button onClick={() => canvas.current?.zoom(1 / ZOOM_STEP)} aria-label="Zoom out" title="Zoom out">−</button><button className="wide" onClick={() => canvas.current?.fit()}>Fit</button></div>}
          {ready && !graph.nodes.length && <div className="graph-empty-stage"><b>No nodes to show</b><p>Turn a node type back on in the legend.</p></div>}
        </div>
        <div className="graph-side" role="region" aria-label="Details">
          {view === 'data' && selected && <NodeDetails id={selected} onSelect={pick}/>}
          {view === 'schema' && selectedSchemaNode && <SchemaDetails node={selectedSchemaNode} schema={schema} onShowNodes={() => showOnly(selectedSchemaNode.label)}/>}
          {!(view === 'data' ? selected : selectedSchemaNode) && <div className="graph-hint">
            <Icon name="network" size={22}/>
            <b>{view === 'data' ? 'Select a node' : 'Select a node type'}</b>
            <p>{view === 'data' ? 'Click any node to see its stored properties and every node it is connected to. Drag nodes, scroll to zoom.' : 'The structure of the graph: each type of node and how the types connect. Click a type to see its indexes, constraints and relationships.'}</p>
            {view === 'schema' && schema && <div className="tag-list">{schema.nodes.map(node => <Badge key={node.key}>{node.label} · {node.count}</Badge>)}</div>}
          </div>}
        </div>
      </div>
      <div className="modal-actions"><button className="secondary" onClick={onClose}>Close</button><button className="primary" onClick={run} disabled={sync.isPending}><Icon name="refresh" size={15}/> {sync.isPending ? 'Synchronizing…' : 'Synchronize graph'}</button></div>
    </div>
  </div></Portal>
}
