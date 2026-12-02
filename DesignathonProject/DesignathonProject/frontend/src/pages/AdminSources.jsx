import { lazy, Suspense, useState } from 'react'
import Icon from '../components/Icon'
import Badge from '../components/Badge'
import Topbar from '../components/Topbar'
import LoadState from '../components/LoadState'
import SourceModal from '../components/sources/SourceModal'
import { useApp } from '../context/AppContext'
import { useGraphSummary } from '../hooks/useGraphSummary'
import { useSources } from '../hooks/useSources'
import { useSyncGraph } from '../hooks/useSyncGraph'
import { sourceDate } from '../api/mappers/source'
import { formatSize } from '../utils/hooks'

// The graph viewer pulls in a large visualization library, so it is only fetched when opened.
const GraphExplorer = lazy(() => import('../components/graph/GraphExplorer'))

const count = (summary, label) => summary?.nodes?.[label] ?? 0

export default function AdminSources() {
  const { notify, addAudit } = useApp()
  const graphQuery = useGraphSummary()
  const sourcesQuery = useSources()
  const sync = useSyncGraph()
  const summary = graphQuery.data
  const sources = sourcesQuery.data || []
  const [query, setQuery] = useState('')
  const [type, setType] = useState('All')
  const [selectedId, setSelectedId] = useState(null)
  const [graph, setGraph] = useState(false)

  const types = [...new Set(sources.map(s => s.type))]
  const selected = sources.find(s => s.id === selectedId) || null
  const shown = sources.filter(s => (type === 'All' || s.type === type) && `${s.name} ${s.document_reference || ''}`.toLowerCase().includes(query.toLowerCase()))
  const chunks = sources.reduce((sum, s) => sum + s.chunk_count, 0)
  const needsReview = sources.filter(s => s.status !== 'Indexed').length

  const synced = result => {
    addAudit('Synchronized policy graph', 'Organization knowledge graph', `${result.total_nodes} nodes · ${result.total_relationships} relationships · embeddings recomputed`)
    notify('Knowledge graph synchronized.')
  }
  const failed = error => notify(error.message, 'error')
  // Both documents feed one graph, so re-indexing a document re-reads every file.
  const reindex = () => sync.mutate(undefined, { onSuccess: synced, onError: failed })

  return <>
    <Topbar title="Knowledge sources" subtitle="The company documents that ground Aegis analysis, and how they were indexed."/>
    <div className="page-content">
      <div className="admin-summary">
        <section><span className="metric-icon purple"><Icon name="book"/></span><div><b>{sources.length}</b><small>Knowledge sources</small></div></section>
        <section><span className="metric-icon green"><Icon name="database"/></span><div><b>{chunks}</b><small>Indexed chunks</small></div></section>
        <section><span className="metric-icon amber"><Icon name="alert"/></span><div><b>{needsReview}</b><small>Needs re-index</small></div></section>
        <section><span className="metric-icon purple"><Icon name="link"/></span><div><b>{summary ? summary.total_relationships : '—'}</b><small>Graph relationships</small></div></section>
      </div>
      <div className="admin-callout"><div className="graph-visual"><i/><i/><i/><i/><i/></div><div><Badge tone="info">KNOWLEDGE GRAPH</Badge>
        {graphQuery.isError
          ? <><h2>The knowledge graph is unreachable</h2><p>{graphQuery.error.message}</p></>
          : <><h2>{summary ? 'Your organization model is loaded' : 'Loading the organization model…'}</h2><p>{summary ? `${count(summary, 'Policy')} policies with ${count(summary, 'PolicySection')} sections, ${count(summary, 'Control')} controls, ${count(summary, 'System')} systems and ${count(summary, 'Owner')} owners are linked across ${summary.total_relationships} relationships.` : 'Reading node and relationship counts.'}</p></>}
      </div><button className="secondary" onClick={() => setGraph(true)}><Icon name="network" size={16}/> View graph</button></div>
      <div className="toolbar"><div className="search-box"><Icon name="search" size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search knowledge sources..."/></div><div className="select-button"><Icon name="filter" size={16}/><select value={type} onChange={e => setType(e.target.value)} aria-label="Filter by type"><option>All</option>{types.map(item => <option key={item}>{item}</option>)}</select></div><span className="result-count">{shown.length} source{shown.length === 1 ? '' : 's'}</span></div>
      <LoadState queries={[sourcesQuery]} label="Reading the company documents…"/>
      {sourcesQuery.data && <div className="table-panel">
        <div className="table-head sources"><span>DOCUMENT</span><span>REFERENCE</span><span>UPDATED</span><span>INDEX</span><span>STATUS</span><span></span></div>
        {shown.map(s => <div className="table-row sources clickable" key={s.id} onClick={() => setSelectedId(s.id)}><div className="doc-title"><span className="file-icon"><Icon name={s.kind === 'sheet' ? 'database' : 'book'}/></span><span><b>{s.name}</b><small>{s.type} · {formatSize(s.size_bytes)}</small></span></div><span>{s.document_reference || '—'}</span><span>{sourceDate(s.updated_at)}</span><div><b>{s.chunk_count} chunks</b><small>{s.dimensions ? `${s.dimensions}d embeddings` : 'Not embedded'}</small></div><Badge tone={s.status === 'Indexed' ? 'success' : 'warning'}>{s.status}</Badge><button className="icon-button small" onClick={e => { e.stopPropagation(); setSelectedId(s.id) }} title="Open source" aria-label={`Open ${s.name}`}><Icon name="more"/></button></div>)}
        {!shown.length && <div className="empty"><span className="icon-box"><Icon name="search"/></span><b>{sources.length ? 'No matching sources' : 'No knowledge sources'}</b><p>{sources.length ? 'Try a different search or type filter.' : 'The company documents were not found on the server.'}</p></div>}
      </div>}
    </div>
    {graph && <Suspense fallback={null}><GraphExplorer onClose={() => setGraph(false)} onSynced={result => { setGraph(false); synced(result) }} onFailed={failed}/></Suspense>}
    {selected && <SourceModal source={selected} onClose={() => setSelectedId(null)} onReindex={reindex} reindexing={sync.isPending} onError={failed}/>}
  </>
}
