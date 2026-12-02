import { useState } from 'react'
import Icon from '../Icon'
import Dropzone from './Dropzone'
import { useApp } from '../../context/AppContext'
import { useUploadCircular } from '../../hooks/useUploadCircular'

// Uploads a regulatory PDF to the backend. Once the server accepts it the dialog closes and the analysis
// is followed in the background (see BackgroundJobs), so the person can keep working anywhere in the app.
// The backend reads the issuer, reference and dates from the document itself.
export default function RegulationUpload({ close }) {
  const { notify, trackAnalysis } = useApp()
  const upload = useUploadCircular()
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [duplicate, setDuplicate] = useState(null)

  const send = force => {
    setError('')
    upload.mutate({ file, force }, {
      onSuccess: result => {
        if (result.duplicate) { setDuplicate(result.circular); return }
        trackAnalysis({ id: result.circular.id, name: result.circular.title || file.name })
        notify('Upload complete. Aegis is analysing it in the background; you will be told when it is done.', 'info')
        close()
      },
      onError: failure => setError(failure.message),
    })
  }

  return <>
    <Dropzone file={file} onFile={picked => { setFile(picked); setError(''); setDuplicate(null) }} onError={message => { setFile(null); setError(message) }}
      error={error} accepted={['pdf']} hint="PDF · Maximum 25 MB" disabled={upload.isPending}/>
    {error && <div className="field-error" role="alert"><Icon name="alert" size={13}/> {error}</div>}
    {!duplicate && <p className="up-note"><Icon name="sparkle" size={13}/> Aegis reads the issuer, reference number and dates from the document. Analysis runs in the background.</p>}
    {duplicate && <div className="confirm-box"><Icon name="alert" size={16}/><span>This file was already analysed as <b>{duplicate.no}</b> ({duplicate.status.toLowerCase()}). You can analyse it again, which replaces its findings and actions.</span></div>}
    <div className="modal-actions">
      <button className="secondary" onClick={close}>Cancel</button>
      {duplicate
        ? <button className="primary" disabled={upload.isPending} onClick={() => send(true)}>{upload.isPending ? 'Uploading…' : 'Analyse again'}</button>
        : <button className="primary" disabled={!file || upload.isPending} onClick={() => send(false)}>{upload.isPending ? 'Uploading…' : 'Analyze regulation'}</button>}
    </div>
  </>
}
