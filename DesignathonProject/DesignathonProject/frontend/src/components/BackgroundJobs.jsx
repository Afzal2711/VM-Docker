import { useState } from 'react'
import Icon from './Icon'
import ProcessingSteps from './upload/ProcessingSteps'
import { useCircularProgress } from '../hooks/useCircularProgress'

// One uploaded regulation being analysed. It follows the server's live progress wherever the person is in
// the app; when processing ends the card goes away and the completion pop-up takes over.
function Job({ job, onDismiss }) {
  const progress = useCircularProgress(job.id)
  const [expanded, setExpanded] = useState(false)
  if (progress.finished) return null

  return <div className="bg-job">
    <div className="bg-job-row">
      <span className="bg-job-spin" aria-hidden/>
      <div className="bg-job-text"><b>Analysing in the background</b><span title={job.name}>{job.name}</span></div>
      <span className="bg-job-pct">{progress.percent}%</span>
      <button className="bg-job-icon-btn" onClick={() => setExpanded(e => !e)} aria-expanded={expanded} title={expanded ? 'Hide steps' : 'Show steps'}><Icon name="down" size={13}/></button>
      <button className="bg-job-icon-btn" onClick={() => onDismiss(job.id)} title="Hide. Processing continues and you will still be told when it is done."><Icon name="close" size={13}/></button>
    </div>
    {expanded
      ? <ProcessingSteps progress={progress}/>
      : <><div className="bg-job-bar"><i style={{ width: `${progress.percent}%` }}/></div><small className="bg-job-msg">{progress.message}</small></>}
  </div>
}

export default function BackgroundJobs({ jobs, onDismiss, raised = false }) {
  if (!jobs.length) return null
  return <div className={`bg-jobs ${raised ? 'raised' : ''}`} aria-live="polite">
    {jobs.map(job => <Job key={job.id} job={job} onDismiss={onDismiss}/>)}
  </div>
}
