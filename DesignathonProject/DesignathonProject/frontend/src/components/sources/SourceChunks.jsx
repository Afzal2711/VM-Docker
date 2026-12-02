import { useState } from 'react'
import Badge from '../Badge'
import Icon from '../Icon'
import LoadState from '../LoadState'
import { useSourceChunks } from '../../hooks/useSourceChunks'
import { displayValue, propertyName, styleOf } from '../../api/mappers/graph'

const HIDDEN_PROPERTIES = ['id']

function Chunk({ chunk }) {
  const properties = Object.entries(chunk.properties).filter(([key]) => !HIDDEN_PROPERTIES.includes(key))
  return <article className="chunk">
    <div className="chunk-head">
      <i style={{ background: styleOf(chunk.label).color }}/>
      <div><b>{chunk.title}</b><small>{styleOf(chunk.label).name} · {chunk.id}</small></div>
      <Badge tone={chunk.embedded ? 'success' : undefined}>{chunk.embedded ? `${chunk.dimensions}-d vector` : 'Not embedded'}</Badge>
    </div>
    <p className="chunk-text">{chunk.content}</p>
    <details className="chunk-more">
      <summary>Stored properties<Icon name="down" size={12}/></summary>
      <dl className="graph-props">{properties.map(([key, value]) => <div key={key}><dt>{propertyName(key)}</dt><dd>{displayValue(value)}</dd></div>)}</dl>
    </details>
    {chunk.embedding_text && <details className="chunk-more">
      <summary>Text that was embedded<Icon name="down" size={12}/></summary>
      <p className="chunk-embedded">{chunk.embedding_text}</p>
    </details>}
  </article>
}

// The chunks indexed from a source, with their real text rather than just counts.
export default function SourceChunks({ sourceId }) {
  const query = useSourceChunks(sourceId)
  const [text, setText] = useState('')
  const [label, setLabel] = useState('All')
  if (!query.data) return <LoadState queries={[query]} label="Reading the indexed chunks…"/>

  const { chunks } = query.data
  const labels = [...new Set(chunks.map(chunk => chunk.label))]
  const needle = text.trim().toLowerCase()
  const shown = chunks.filter(chunk =>
    (label === 'All' || chunk.label === label) &&
    (!needle || `${chunk.title} ${chunk.id} ${chunk.content}`.toLowerCase().includes(needle)))

  return <div className="source-pane">
    <div className="source-filter">
      <div className="search-box"><Icon name="search" size={15}/><input value={text} onChange={e => setText(e.target.value)} placeholder="Search the indexed text…" aria-label="Search chunks"/></div>
      {labels.length > 1 && <div className="select-button"><select value={label} onChange={e => setLabel(e.target.value)} aria-label="Filter by type"><option value="All">All types</option>{labels.map(item => <option key={item} value={item}>{styleOf(item).name}</option>)}</select></div>}
      <span className="result-count">{shown.length} of {chunks.length}</span>
    </div>
    <div className="chunk-list">
      {shown.map(chunk => <Chunk key={chunk.id} chunk={chunk}/>)}
      {!shown.length && <p className="graph-empty">No chunk matches this search.</p>}
    </div>
  </div>
}
