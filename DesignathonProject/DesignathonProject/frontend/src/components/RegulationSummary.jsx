import Icon from './Icon'

// The plain-language summary Aegis wrote for a circular: what changed, who it affects and what it means for us.
export default function RegulationSummary({ summary }) {
  if (!summary) {
    return <section className="ov-card ov-summary empty-summary"><Icon name="sparkle" size={16}/><span>The plain-language summary appears once the analysis finishes.</span></section>
  }
  const changes = summary.key_changes || []
  const dates = summary.key_dates || []
  return <section className="ov-card ov-summary">
    <div className="ov-summary-head"><span className="ov-spark"><Icon name="sparkle" size={14}/></span><b>{summary.headline}</b></div>
    <p className="ov-lede">{summary.summary}</p>
    {(changes.length > 0 || summary.who_is_affected || dates.length > 0) && <div className="ov-summary-cols">
      {changes.length > 0 && <div className="ov-block"><h4>What changed</h4><ul>{changes.map(change => <li key={change}>{change}</li>)}</ul></div>}
      {(summary.who_is_affected || dates.length > 0) && <div className="ov-side">
        {summary.who_is_affected && <div className="ov-block"><h4>Who is affected</h4><p>{summary.who_is_affected}</p></div>}
        {dates.length > 0 && <div className="ov-block"><h4>Key dates</h4><ul className="ov-dates">{dates.map(d => <li key={d}><Icon name="clock" size={11}/><span>{d}</span></li>)}</ul></div>}
      </div>}
    </div>}
    {summary.impact_on_us && <div className="ov-impact"><h4>What this means for us</h4><p>{summary.impact_on_us}</p></div>}
  </section>
}
