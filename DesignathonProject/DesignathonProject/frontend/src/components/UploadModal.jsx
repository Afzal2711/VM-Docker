import Icon from './Icon'
import Portal from './Portal'
import RegulationUpload from './upload/RegulationUpload'
import { useEscape } from '../utils/hooks'

// Upload dialog for a regulatory publication, which the backend analyses for obligations.
export default function UploadModal({ close }) {
  useEscape(close)

  return <Portal><div className="modal-backdrop" onMouseDown={e => e.target === e.currentTarget && close()}>
    <div className="modal" role="dialog" aria-modal="true" aria-label="Add regulation">
      <div className="modal-head"><div><h2>Add regulation</h2><p>Upload a regulatory publication to analyze its obligations.</p></div><button className="icon-button" onClick={close} aria-label="Close"><Icon name="close"/></button></div>
      <RegulationUpload close={close}/>
    </div>
  </div></Portal>
}
