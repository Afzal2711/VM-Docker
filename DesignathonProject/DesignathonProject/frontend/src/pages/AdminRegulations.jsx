import Icon from '../components/Icon'
import Topbar from '../components/Topbar'
import RegulationBrowser from '../components/RegulationBrowser'
import LoadState from '../components/LoadState'
import { useApp } from '../context/AppContext'
import { useCirculars } from '../hooks/useCirculars'
import { useDeleteCircular } from '../hooks/useDeleteCircular'

// Administrators upload regulations here, check regulator websites and can remove them. Officers only read them.
export default function AdminRegulations() {
  const { openUpload, notify, feed, syncFeed, regulationFocus } = useApp()
  const circularsQuery = useCirculars()
  const deleteCircular = useDeleteCircular()
  const waiting = feed.reduce((sum, site) => sum + site.items.length, 0)

  const remove = (circular, closeModal) => deleteCircular.mutate({ id: circular.id }, {
    onSuccess: () => { closeModal(); notify(`${circular.title} was removed.`) },
    onError: error => notify(error.message, 'error'),
  })

  return <>
    <Topbar title="Regulations" subtitle="Upload and maintain the regulatory publications that Aegis analyzes for officers." action={<button className="primary" onClick={() => openUpload('regulation')}><Icon name="plus" size={16}/> Add regulation</button>}/>
    <div className="page-content">
      <section className="panel feed-panel">
        <div className="panel-head">
          <div><h2>Regulator websites</h2><p>Recent publications on each regulator’s website. Download the PDF and add it as a regulation to analyse it.</p></div>
          <button className="secondary" onClick={() => syncFeed(null)} disabled={!waiting}><Icon name="refresh" size={15}/> Check all</button>
        </div>
        <div className="feed-grid">{feed.map(site => <div className="feed-card" key={site.reg}>
          <div className="feed-top"><span className={`reg-logo ${site.reg.toLowerCase()}`}>{site.reg.slice(0, 2)}</span><div><b>{site.reg}</b><small><Icon name="globe" size={11}/> {site.site}</small></div></div>
          <div className="feed-meta"><span>Last checked</span><b>{site.checked}</b></div>
          <ul className="feed-items">{site.items.map(item => <li key={item.no}>{item.title}</li>)}</ul>
          <button className="secondary feed-sync" onClick={() => syncFeed(site.reg)} disabled={!site.items.length}>{site.items.length ? 'Check now' : 'Up to date'}</button>
        </div>)}</div>
      </section>
      {circularsQuery.data
        ? <RegulationBrowser circulars={circularsQuery.data} initialId={regulationFocus?.id ?? null} canManage showSummary={false} onRemove={remove} emptyHint="Add a regulation to start the analysis."/>
        : <LoadState queries={[circularsQuery]} label="Loading regulations…"/>}
    </div>
  </>
}
