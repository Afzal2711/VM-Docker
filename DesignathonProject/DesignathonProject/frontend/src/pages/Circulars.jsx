import Icon from '../components/Icon'
import Topbar from '../components/Topbar'
import RegulationBrowser from '../components/RegulationBrowser'
import LoadState from '../components/LoadState'
import { useApp } from '../context/AppContext'
import { useCirculars } from '../hooks/useCirculars'
import { downloadCsv } from '../utils/downloadCsv'

// Everyone can read the register. Officers can add regulations and jump to the review queue;
// only administrators can re-run or remove them.
export default function Circulars() {
  const { role, openFinding, openUpload, regulationFocus } = useApp()
  const isOfficer = role === 'officer'
  const circularsQuery = useCirculars()
  const circulars = circularsQuery.data || []
  const exportRegister = () => downloadCsv('aegis-regulations.csv', [
    ['Regulation', 'Issuer', 'Reference', 'Type', 'Published', 'Effective', 'Added to Aegis', 'Obligations', 'Open gaps', 'Status'],
    ...circulars.map(c => [c.title, c.issuer, c.no, c.type, c.date, c.effective, c.added, c.obligations, c.gaps, c.status]),
  ])

  return <>
    <Topbar title="Regulations" subtitle="Regulatory publications and the obligations Aegis extracted from them." action={<><button className="secondary" onClick={exportRegister} disabled={!circulars.length}><Icon name="download" size={16}/> Export register</button>{isOfficer && <button className="primary" onClick={() => openUpload('regulation')}><Icon name="plus" size={16}/> Add regulation</button>}</>}/>
    <div className="page-content">
      {circularsQuery.data
        ? <RegulationBrowser circulars={circulars} initialId={regulationFocus?.id ?? null} onReview={isOfficer ? openFinding : undefined} emptyHint={isOfficer ? 'Add a regulation to start the analysis.' : 'No regulations have been added yet.'}/>
        : <LoadState queries={[circularsQuery]} label="Loading regulations…"/>}
    </div>
  </>
}
