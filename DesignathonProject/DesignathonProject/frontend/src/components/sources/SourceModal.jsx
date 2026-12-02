import { useState } from 'react'
import Icon from '../Icon'
import Badge from '../Badge'
import Portal from '../Portal'
import SourceChunks from './SourceChunks'
import SourceDocument from './SourceDocument'
import { useEscape, formatSize } from '../../utils/hooks'
import { useDownloadSource } from '../../hooks/useDownloadSource'
import { styleOf } from '../../api/mappers/graph'
import { sourceDate } from '../../api/mappers/source'
import '../../styles/detail.css'
import './sources.css'

const TABS = [['overview', 'Overview'], ['chunks', 'Indexed chunks'], ['document', 'Whole document']]

function Overview({ source }) {
  return <div className="source-pane">
    <div className="detail-summary">
      <section><b>{source.chunk_count}</b><span>Indexed chunks</span></section>
      <section><b>{source.embedded_count}</b><span>With embeddings</span></section>
      <section><b>{source.dimensions ?? '—'}</b><span>Vector dimensions</span></section>
    </div>
    <dl className="graph-props">
      <div><dt>File</dt><dd>{source.name} · {formatSize(source.size_bytes)}{source.pages ? ` · ${source.pages} pages` : ''}</dd></div>
      <div><dt>Document reference</dt><dd>{source.document_reference || '—'}{source.version ? ` · version ${source.version}` : ''}</dd></div>
      <div><dt>Last updated</dt><dd>{sourceDate(source.updated_at)}</dd></div>
    </dl>
    <h4>What was extracted from it</h4>
    <div className="tag-list">{source.labels.map(item => <Badge key={item.label}><i className="tag-dot" style={{ background: styleOf(item.label).color }}/>{item.count} {styleOf(item.label).name.toLowerCase()}</Badge>)}</div>
    <p className="graph-empty">Open “Indexed chunks” to read the text that gap analysis searches, or “Whole document” to read the source itself.</p>
  </div>
}

// What the administrator sees for one company document: the indexing summary, the real indexed chunks and the
// whole document.
export default function SourceModal({ source, onClose, onReindex, reindexing, onError }) {
  useEscape(onClose)
  const [tab, setTab] = useState('overview')
  const download = useDownloadSource()

  return <Portal><div className="modal-backdrop" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <div className="modal source-modal" role="dialog" aria-modal="true" aria-label={source.name}>
      <div className="modal-head"><div><Badge tone={source.status === 'Indexed' ? 'success' : 'warning'}>{source.status}</Badge><h2>{source.name}</h2><p>{source.type}</p></div><button className="icon-button" onClick={onClose} aria-label="Close"><Icon name="close"/></button></div>
      <div className="segmented" role="tablist" aria-label="Source views">
        {TABS.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'on' : ''} onClick={() => setTab(id)}>{label}</button>)}
      </div>
      {tab === 'overview' && <Overview source={source}/>}
      {tab === 'chunks' && <SourceChunks sourceId={source.id}/>}
      {tab === 'document' && <SourceDocument source={source}/>}
      <div className="modal-actions">
        <button className="secondary" disabled={download.isPending} onClick={() => download.mutate({ id: source.id, fileName: source.name }, { onError })}><Icon name="download" size={15}/> {download.isPending ? 'Downloading…' : 'Download original'}</button>
        <button className="secondary" disabled={reindexing} onClick={onReindex}><Icon name="refresh" size={15}/> {reindexing ? 'Re-indexing…' : 'Re-index'}</button>
        <button className="primary" onClick={onClose}>Done</button>
      </div>
    </div>
  </div></Portal>
}
