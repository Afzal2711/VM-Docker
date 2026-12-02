const pad = n => String(n).padStart(2, '0')

export function todayTimeLabel() {
  const now = new Date()
  return `Today, ${pad(now.getHours())}:${pad(now.getMinutes())}`
}
