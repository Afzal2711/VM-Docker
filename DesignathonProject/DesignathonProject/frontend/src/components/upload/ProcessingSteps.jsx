import Icon from '../Icon'

// The pipeline stages grouped into the steps the user sees.
const STEPS = [
  { label: 'Reading the PDF', stages: ['queued', 'parsing', 'structuring'] },
  { label: 'Extracting obligations', stages: ['extracting', 'consolidating', 'extracted'] },
  { label: 'Mapping to policies & controls', stages: ['analysing', 'analysed'] },
  { label: 'Drafting the action plan', stages: ['planning', 'planned'] },
]

function stepIndex(stage, events) {
  if (stage !== 'failed') return STEPS.findIndex(step => step.stages.includes(stage))
  const before = [...events].reverse().find(e => e.stage !== 'failed')
  return before ? STEPS.findIndex(step => step.stages.includes(before.stage)) : 0
}

// Live progress of a circular being processed; `progress` comes from useCircularProgress.
export default function ProcessingSteps({ progress }) {
  const current = stepIndex(progress.stage, progress.events)
  const complete = progress.finished && progress.stage === 'planned'

  return <div className="processing live" aria-live="polite">
    {STEPS.map((step, index) => {
      const done = complete || index < current
      const active = !done && index === current
      return <div key={step.label} className={active ? 'active' : ''}>
        <span>{step.label}</span>
        {done && <Icon name="check" size={15}/>}
        {active && (progress.failed ? <Icon name="alert" size={15}/> : <i/>)}
        {!done && !active && <small>Waiting</small>}
      </div>
    })}
    <div className="processing-bar"><span style={{ width: `${complete ? 100 : progress.percent}%` }}/></div>
    <p className={`processing-message ${progress.failed ? 'failed' : ''}`}>{progress.message}</p>
    {progress.error && !progress.finished && <p className="processing-message failed">{progress.error}</p>}
  </div>
}
