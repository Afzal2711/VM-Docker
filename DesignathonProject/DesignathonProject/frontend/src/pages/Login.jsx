import { useEffect, useRef, useState } from 'react'
import Icon from '../components/Icon'
import Logo, { Wordmark } from '../components/Logo'
import { useLogin } from '../hooks/useLogin'
import { useEscape } from '../utils/hooks'
import { isEmail } from '../utils/validation'
import './Login.css'

// Unscaled size of the 3D scene, in px (see .lp-scene in Login.css).
const SCENE_W = 640
const SCENE_H = 430

// Regulator tokens that orbit the core, evenly spaced around the ring.
const REGULATORS = [
  { label: 'RBI', hue: '#8aa4ff' },
  { label: 'SEBI', hue: '#6fcf9f' },
  { label: 'IRDAI', hue: '#f0a56a' },
  { label: 'DPDP', hue: '#b9a2ff' },
]

// Short capability notes that flank the 3D scene, filling the sides of the page.
const LEFT_NOTES = [
  { icon: 'file', title: 'Ingest', text: 'Reads new RBI, SEBI, IRDAI and MeitY circulars as they land.' },
  { icon: 'scan', title: 'Extract', text: 'Pulls every obligation with a verbatim, clause-level citation.' },
]
const RIGHT_NOTES = [
  { icon: 'network', title: 'Map & flag', text: 'Matches obligations to policies and controls, and surfaces gaps.' },
  { icon: 'badgeCheck', title: 'Sign off', text: 'An officer approves each finding. Every step is audit-logged.' },
]

function Notes({ items, side }) {
  return <div className={`lp-notes ${side}`}>
    {items.map(n => <div className="lp-note" key={n.title}>
      <span><Icon name={n.icon} size={16}/></span>
      <div><b>{n.title}</b><small>{n.text}</small></div>
    </div>)}
  </div>
}

const LAYERS = [
  { cls: 'p1', title: 'Circular', lines: ['w90', 'w70', 'w80', 'w50'] },
  { cls: 'p2', title: 'Obligations', lines: ['w60', 'w85', 'w45'] },
  { cls: 'p3', title: 'Controls', lines: ['w75', 'w55'] },
]

/* ─── 3D stage: stacked layers + orbiting regulators ───────────── */
function Stage() {
  const stageRef = useRef(null)

  // The page never scrolls, so scale the whole scene to whatever space is left under the copy.
  useEffect(() => {
    const el = stageRef.current
    if (!el) return undefined
    const fit = () => {
      const scale = Math.min(1, el.clientHeight / SCENE_H, el.clientWidth / SCENE_W)
      el.style.setProperty('--sc', Math.max(scale, 0.3).toFixed(3))
    }
    fit()
    const observer = new ResizeObserver(fit)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  return <div className="lp-stage">
    <Notes items={LEFT_NOTES} side="left"/>
    <div className="lp-mid" ref={stageRef} aria-hidden>
    <div className="lp-scene"><div className="lp-world">
      <div className="lp-stack">
        {LAYERS.map(layer => <div key={layer.cls} className={`lp-plate ${layer.cls}`}>
          <span className="lp-plate-title">{layer.title}</span>
          {layer.lines.map((w, i) => <i key={i} className={w}/>)}
        </div>)}

        <div className="lp-orbit">
          <div className="lp-orbit-spin">
            {REGULATORS.map((r, i) => <div key={r.label} className="lp-tok" style={{ '--a': `${i * 90}deg`, '--hue': r.hue }}>
              <div className="lp-tok-fix"><div className="lp-tok-counter"><div className="lp-tok-face"><b/>{r.label}</div></div></div>
            </div>)}
          </div>
        </div>

        <div className="lp-core"><div className="lp-core-in"><Icon name="shield" size={40}/></div></div>
      </div>
    </div></div>
    </div>
    <Notes items={RIGHT_NOTES} side="right"/>
  </div>
}

/* ─── Landing page ─────────────────────────────────────────────── */
export default function Login({ onLogin, notice = '' }) {
  // After a session ends the sign-in card opens by itself, with the reason.
  const [open, setOpen] = useState(Boolean(notice))
  const pageRef = useRef(null)

  // Parallax: write pointer position to CSS variables so the scene tilts without re-rendering.
  const track = e => {
    const el = pageRef.current
    if (!el) return
    el.style.setProperty('--mx', ((e.clientX / window.innerWidth) - 0.5).toFixed(3))
    el.style.setProperty('--my', ((e.clientY / window.innerHeight) - 0.5).toFixed(3))
  }

  return <div className="lp" ref={pageRef} onMouseMove={track}>
    <div className="lp-aurora a"/><div className="lp-aurora b"/>
    <div className="lp-stars"/>
    <div className="lp-floor"/>

    <header className="lp-top">
      <div className="lp-brand"><Logo size={36}/><span><Wordmark/></span></div>
      <span className="lp-status"><i/> Regulators synced</span>
    </header>

    <main className="lp-main">
      <div className="lp-copy">
        <div className="lp-eyebrow"><Icon name="sparkle" size={13}/> AI Regulatory Change &amp; Compliance Copilot</div>
        <h1>Every regulation.<br/><span>Accounted for.</span></h1>
        <p>Aegis reads each new circular, extracts the obligations, maps them to your controls and routes every finding to an officer for sign-off.</p>
        <button className="lp-start" onClick={() => setOpen(true)}>Get started <Icon name="arrow" size={17}/></button>
      </div>
      <Stage/>
    </main>

    {open && <SignIn onClose={() => setOpen(false)} onLogin={onLogin} notice={notice}/>}
  </div>
}

/* ─── Sign in ──────────────────────────────────────────────────── */
// Sample accounts for the shortcuts below; seeded accounts share the sample password (SEED_USER_PASSWORD on the server).
const SAMPLE_PASSWORD = 'aegis-access'
const SHORTCUTS = [
  { label: 'Compliance Officer', email: 'ananya.rao@arthveda.in' },
  { label: 'Action Owner', email: 'priya.nair@arthveda.in' },
  { label: 'System Administrator', email: 'admin@aegis.ai' },
]

function SignIn({ onClose, onLogin, notice }) {
  const [email, setEmail] = useState(SHORTCUTS[0].email)
  const [password, setPassword] = useState(SAMPLE_PASSWORD)
  const [showPassword, setShowPassword] = useState(false)
  const [remember, setRemember] = useState(true)
  const [resetSent, setResetSent] = useState(false)
  const [errors, setErrors] = useState({})
  const login = useLogin()
  useEscape(onClose)

  const signIn = (address, secret) => login.mutate({ email: address, password: secret, remember }, {
    onSuccess: onLogin,
    onError: error => setErrors({ form: error.message }),
  })
  const submit = e => {
    e.preventDefault()
    const next = {}
    if (!isEmail(email)) next.email = 'Enter a valid work email address.'
    if (!password) next.password = 'Enter your password to continue.'
    setErrors(next)
    if (Object.keys(next).length) return
    signIn(email, password)
  }
  const forgot = () => {
    if (!isEmail(email)) { setErrors({ email: 'Enter your work email first, then request a reset link.' }); return }
    setErrors({})
    setResetSent(true)
  }
  const fillCredentials = address => {
    setEmail(address)
    setPassword(SAMPLE_PASSWORD)
    setErrors({})
    setResetSent(false)
  }

  return <div className="sg-overlay" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <form className="sg-card" onSubmit={submit} noValidate role="dialog" aria-modal="true" aria-label="Sign in">
      <button type="button" className="sg-close" onClick={onClose} aria-label="Close"><Icon name="close" size={15}/></button>

      <div className="sg-brand"><Logo size={42}/><span><Wordmark/></span></div>
      <div className="sg-eyebrow">SECURE COMPLIANCE WORKSPACE</div>
      <h2>Welcome back</h2>
      <p className="sg-sub">Sign in with your work email to review regulatory changes and track the compliance actions assigned to owners.</p>
      {notice && !errors.form && <div className="sg-error" role="status"><Icon name="alert" size={12}/> {notice}</div>}

      <label htmlFor="sg-email">Work email</label>
      <input id="sg-email" className={errors.email ? 'invalid' : ''} type="email" value={email} onChange={e => { setEmail(e.target.value); setErrors(x => ({ ...x, email: '' })); setResetSent(false) }} autoComplete="username" autoFocus aria-invalid={Boolean(errors.email)}/>
      {errors.email && <div className="sg-error" role="alert"><Icon name="alert" size={12}/> {errors.email}</div>}

      <label htmlFor="sg-password">Password</label>
      <div className={`sg-password ${errors.password ? 'invalid' : ''}`}>
        <input id="sg-password" type={showPassword ? 'text' : 'password'} value={password} onChange={e => { setPassword(e.target.value); setErrors(x => ({ ...x, password: '' })) }} autoComplete="current-password" aria-invalid={Boolean(errors.password)}/>
        <button type="button" onClick={() => setShowPassword(s => !s)} aria-label={showPassword ? 'Hide password' : 'Show password'} title={showPassword ? 'Hide password' : 'Show password'}><Icon name={showPassword ? 'eyeOff' : 'eye'} size={16}/></button>
      </div>
      {errors.password && <div className="sg-error" role="alert"><Icon name="alert" size={12}/> {errors.password}</div>}
      {errors.form && <div className="sg-error" role="alert"><Icon name="alert" size={12}/> {errors.form}</div>}

      <div className="sg-row">
        <label className="sg-check"><input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)}/> Keep me signed in</label>
        <button type="button" className="sg-text" onClick={forgot} disabled={resetSent}>{resetSent ? 'Reset link sent' : 'Forgot password?'}</button>
      </div>

      <button type="submit" className="sg-submit" disabled={login.isPending}><Icon name="lock" size={16}/> {login.isPending ? 'Signing in…' : 'Sign in securely'}</button>

      <div className="sg-switch">
        <span>Autofill credentials for</span>
        {SHORTCUTS.map((s, i) => <span key={s.email} className="sg-switch-item">
          {i > 0 && <i/>}
          <button type="button" onClick={() => fillCredentials(s.email)} disabled={login.isPending}>{s.label}</button>
        </span>)}
      </div>

      <div className="sg-foot"><Icon name="shield" size={13}/> Protected by enterprise-grade encryption</div>
    </form>
  </div>
}
