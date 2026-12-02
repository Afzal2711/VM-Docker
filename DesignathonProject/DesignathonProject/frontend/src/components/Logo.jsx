import { useId } from 'react'

// Aegis brand mark - a free-standing, layered "glass shield" (no box behind it):
//   two-tone facets = a regulation folded into protection,
//   glass inner panel = the policy document being read,
//   mint check ribbon = obligations met,  sparkle = the AI copilot.
// Keep in sync with public/favicon.svg (the browser tab icon).
export default function Logo({ size = 34 }) {
  const id = useId().split(':').join('')
  const u = n => `url(#${id}${n})`
  return <svg className="app-logo" width={size} height={size} viewBox="0 0 64 64" fill="none" role="img" aria-label="Aegis">
    <defs>
      <linearGradient id={`${id}l`} x1="10" y1="6" x2="32" y2="60" gradientUnits="userSpaceOnUse">
        <stop stopColor="#C4AEFF"/>
        <stop offset="1" stopColor="#7357EE"/>
      </linearGradient>
      <linearGradient id={`${id}r`} x1="54" y1="8" x2="32" y2="60" gradientUnits="userSpaceOnUse">
        <stop stopColor="#6A4CE8"/>
        <stop offset="1" stopColor="#33259F"/>
      </linearGradient>
      <linearGradient id={`${id}c`} x1="20" y1="40" x2="48" y2="20" gradientUnits="userSpaceOnUse">
        <stop stopColor="#46E0B0"/>
        <stop offset="1" stopColor="#B8FFF0"/>
      </linearGradient>
      <linearGradient id={`${id}s`} x1="48" y1="2" x2="58" y2="14" gradientUnits="userSpaceOnUse">
        <stop stopColor="#FFFFFF"/>
        <stop offset="1" stopColor="#8EF0D4"/>
      </linearGradient>
    </defs>
    {/* shield facets */}
    <path d="M32 3.5 8 12v20c0 14.2 9.6 24 24 29.5V3.5Z" fill={u('l')}/>
    <path d="M32 3.5 56 12v20c0 14.2-9.6 24-24 29.5V3.5Z" fill={u('r')}/>
    <path d="M32 3.5 56 12 32 20 8 12 32 3.5Z" fill="#fff" opacity=".16"/>
    {/* glass document panel */}
    <path d="M32 12.5 49 18.2v13.6c0 9.8-6.8 16.8-17 21C21.8 48.6 15 41.6 15 31.8V18.2l17-5.7Z"
      fill="#fff" fillOpacity=".12" stroke="#fff" strokeOpacity=".4" strokeWidth="1.2"/>
    {/* check ribbon, with a soft shadow so it lifts off the glass */}
    <path d="M21.5 33.5 29 41l17.5-19" stroke="#1E1470" strokeOpacity=".4" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" transform="translate(0 1.4)"/>
    <path d="M21.5 33.5 29 41l17.5-19" stroke={u('c')} strokeWidth="6.4" strokeLinecap="round" strokeLinejoin="round"/>
    {/* AI sparkle */}
    <path d="M53.5 1C54.2 5.6 55.4 6.8 60 7.5 55.4 8.2 54.2 9.4 53.5 14 52.8 9.4 51.6 8.2 47 7.5 51.6 6.8 52.8 5.6 53.5 1Z" fill={u('s')}/>
  </svg>
}

// Two-tone wordmark: AEGIS in the surrounding text colour, AI in the brand gradient.
export function Wordmark() {
  return <span className="wordmark">AEGIS<b>AI</b></span>
}
