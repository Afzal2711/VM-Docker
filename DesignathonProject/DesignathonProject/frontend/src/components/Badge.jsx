export default function Badge({ children, tone = 'neutral', title }) {
  return <span className={`badge ${tone}`} title={title}>{children}</span>
}
