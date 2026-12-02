// The backend stores the issuer as written on the circular. The UI shows a short regulator code,
// found by checking which of these phrases the issuer contains. Order matters: the first match wins.
const REGULATOR_MARKERS = [
  ['RBI', ['Reserve Bank', 'RBI']],
  ['SEBI', ['Securities and Exchange Board', 'SEBI']],
  ['IRDAI', ['Insurance Regulatory', 'IRDAI']],
  ['MeitY', ['CERT-In', 'Electronics and Information Technology', 'MeitY', 'Data Protection Board']],
]

export const OTHER_REGULATOR = 'Other'

export function regulatorCode(issuer) {
  if (!issuer) return OTHER_REGULATOR
  const match = REGULATOR_MARKERS.find(([, markers]) => markers.some(marker => issuer.includes(marker)))
  return match ? match[0] : OTHER_REGULATOR
}
