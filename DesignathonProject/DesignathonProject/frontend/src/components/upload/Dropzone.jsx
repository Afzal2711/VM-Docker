import { useRef, useState } from 'react'
import Icon from '../Icon'
import { formatSize } from '../../utils/hooks'

export const MAX_BYTES = 25 * 1024 * 1024

// File picker with drag and drop. `accepted` lists lowercase extensions without the dot.
export default function Dropzone({ file, onFile, onError, error, accepted, hint, disabled }) {
  const input = useRef(null)
  const [dragging, setDragging] = useState(false)

  const choose = picked => {
    if (!picked || disabled) return
    const extension = picked.name.split('.').pop().toLowerCase()
    if (!accepted.includes(extension)) { onError(`Unsupported file type. Upload a ${accepted.map(a => a.toUpperCase()).join(', ')} file.`); return }
    if (picked.size > MAX_BYTES) { onError('This file is larger than 25 MB. Choose a smaller file.'); return }
    onFile(picked)
  }

  return <div
    className={`dropzone ${file ? 'has-file' : ''} ${dragging ? 'dragging' : ''} ${error ? 'has-error' : ''}`}
    onClick={() => !disabled && input.current?.click()}
    onDragOver={e => { e.preventDefault(); setDragging(true) }}
    onDragLeave={() => setDragging(false)}
    onDrop={e => { e.preventDefault(); setDragging(false); choose(e.dataTransfer.files?.[0]) }}
  >
    <input ref={input} type="file" accept={accepted.map(a => `.${a}`).join(',')} hidden onChange={e => { choose(e.target.files?.[0]); e.target.value = '' }}/>
    <span className="upload-icon"><Icon name={file ? 'file' : 'upload'} size={23}/></span>
    {file
      ? <><b>{file.name}</b><p>{formatSize(file.size)} · Ready to process</p></>
      : <><b>{dragging ? 'Release to upload' : 'Drop a file here, or click to browse'}</b><p>{hint}</p></>}
  </div>
}
