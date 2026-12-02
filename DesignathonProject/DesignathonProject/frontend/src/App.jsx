import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import Icon from './components/Icon'
import Shell from './components/Shell'
import Toast from './components/Toast'
import UploadModal from './components/UploadModal'
import Chat from './components/Chat'
import BackgroundJobs from './components/BackgroundJobs'
import CompletionToasts from './components/CompletionToasts'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Circulars from './pages/Circulars'
import ReviewQueue from './pages/ReviewQueue'
import Actions from './pages/Actions'
import Audit from './pages/Audit'
import AdminSources from './pages/AdminSources'
import AdminRegulations from './pages/AdminRegulations'
import AdminPage from './pages/AdminPage'
import { AppContext } from './context/AppContext'
import { useFindings } from './hooks/useFindings'
import { useFinishedAnalyses } from './hooks/useFinishedAnalyses'
import { useLogAudit } from './hooks/useLogAudit'
import { useRegulatorFeed } from './hooks/useRegulatorFeed'
import { fetchCurrentUser } from './hooks/useLogin'
import { useSettings } from './hooks/useSettings'
import { useKnowledgeSources } from './hooks/useKnowledgeSources'
import { session } from './api/session'
import { navByRole } from './data/seed'

// The page each role lands on after signing in.
const HOME = { officer: 'dashboard', action_owner: 'actions', admin: 'sources' }
const SESSION_ENDED = 'Your session has ended. Sign in again to continue.'

export default function App() {
  const queryClient = useQueryClient()
  // The signed-in person, from the server. `booting` is true while a token kept from an earlier visit is checked.
  const [user, setUser] = useState(null)
  const [booting, setBooting] = useState(() => Boolean(session.restore()))
  const [signInNotice, setSignInNotice] = useState('')
  const [page, setPage] = useState('dashboard')
  const [upload, setUpload] = useState(false) // whether the Add regulation dialog is open
  const [chat, setChat] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const [unread, setUnread] = useState(true)
  const [focus, setFocus] = useState(null)
  // The regulation to open when its Regulations page is shown, e.g. after its background analysis finished.
  const [regulationFocus, setRegulationFocus] = useState(null)
  // Uploaded regulations whose analysis is followed in the background: [{ id, name }].
  const [analyses, setAnalyses] = useState([])
  const [toast, setToast] = useState(null)
  const autoCollapsed = useRef(false)
  const toastTimer = useRef(null)

  const { settings, setSettings } = useSettings()
  const { jobs, setJobs } = useKnowledgeSources()
  const { feed, markChecked } = useRegulatorFeed()
  const logAudit = useLogAudit()

  const role = user?.roleKey || null
  const findings = useFindings({ enabled: role === 'officer' })
  const forgetAnalyses = useCallback(ids => setAnalyses(all => all.filter(j => !ids.includes(j.id))), [])
  const watching = useMemo(() => analyses.map(job => job.id), [analyses])
  const { finished, dismiss: dismissFinished, clear: clearFinished } = useFinishedAnalyses(Boolean(role), watching, forgetAnalyses)
  const pending = (findings.data || []).filter(f => f.status === 'Pending review').length

  const notify = useCallback((message, tone = 'success') => {
    window.clearTimeout(toastTimer.current)
    setToast({ id: Date.now(), message, tone })
    toastTimer.current = window.setTimeout(() => setToast(null), 3200)
  }, [])

  // The review queue has its own list pane, so the main sidebar minimizes itself
  // there to give the three-pane review screen room. It restores when you leave,
  // unless you toggled it manually.
  const go = next => {
    if (next === 'review' && !collapsed) { setCollapsed(true); autoCollapsed.current = true }
    else if (next !== 'review' && autoCollapsed.current) { setCollapsed(false); autoCollapsed.current = false }
    setPage(next)
  }
  const navigate = next => { setFocus(null); setRegulationFocus(null); go(next) }
  const openFinding = id => { setFocus({ id, n: Date.now() }); go('review') }
  const trackAnalysis = job => setAnalyses(all => [...all.filter(j => j.id !== job.id), job])
  const stopTracking = id => setAnalyses(all => all.filter(j => j.id !== id))
  // Clicking the completion pop-up of a finished analysis opens that regulation on the Regulations page.
  const openRegulation = id => {
    dismissFinished(id)
    stopTracking(id)
    setFocus(null)
    setRegulationFocus({ id, n: Date.now() })
    go(role === 'admin' ? 'regulations' : 'circulars')
  }
  const toggleSidebar = () => { autoCollapsed.current = false; setCollapsed(c => !c) }
  // Everything cached belongs to the previous person (owners are only sent their own actions), so it is dropped.
  const begin = useCallback(person => {
    queryClient.clear()
    setUser(person)
    setSignInNotice('')
    setCollapsed(false)
    autoCollapsed.current = false
    setFocus(null)
    setRegulationFocus(null)
    setAnalyses([])
    clearFinished()
    setChat(false)
    setUpload(false)
    setPage(HOME[person.roleKey])
  }, [queryClient, clearFinished])
  const endSession = useCallback((notice = '') => {
    session.clear()
    queryClient.clear()
    setUser(null)
    setAnalyses([])
    clearFinished()
    setChat(false)
    setUpload(false)
    setToast(null)
    setSignInNotice(notice)
  }, [queryClient, clearFinished])
  const logout = () => endSession()

  // A token kept from an earlier visit signs the person straight back in; one the server rejects is dropped.
  useEffect(() => {
    if (!session.token) return undefined
    let cancelled = false
    fetchCurrentUser()
      .then(person => { if (!cancelled) begin(person) })
      .catch(() => session.clear())
      .finally(() => { if (!cancelled) setBooting(false) })
    return () => { cancelled = true }
  }, [begin])

  // The server answers 401 when a token has expired or the account was suspended while signed in.
  useEffect(() => {
    session.onUnauthorized(() => endSession(SESSION_ENDED))
    return () => session.onUnauthorized(null)
  }, [endSession])

  // For changes the backend does not record itself (mocked admin features). Server-side changes
  // such as reviews, action updates, uploads and deletes are audited by the backend.
  const addAudit = (action, target, detail) => logAudit.mutate(
    { action, target, detail },
    { onError: error => notify(`The audit entry could not be saved: ${error.message}`, 'error') },
  )

  // Aegis does not crawl regulator websites yet: checking a site lists what it published,
  // and the administrator downloads the PDF and adds it as a regulation.
  const syncFeed = only => {
    const sites = feed.filter(s => !only || s.reg === only)
    const waiting = sites.reduce((sum, s) => sum + s.items.length, 0)
    markChecked(only)
    notify(waiting
      ? `${waiting} publication${waiting === 1 ? '' : 's'} listed. Download the PDF from the regulator website and add it as a regulation to analyse it.`
      : 'Regulator websites are already up to date.', waiting ? 'info' : 'success')
  }

  const context = {
    role, user, notify, navigate, openFinding, unread, setUnread, trackAnalysis, regulationFocus,
    jobs, setJobs, settings, setSettings, addAudit,
    openUpload: () => setUpload(true),
    feed, syncFeed,
  }

  if (booting) return null
  if (!role) return <Login onLogin={begin} notice={signInNotice}/>
  // Regulations, the audit trail and the assistant are open to everyone; the other pages depend on the role.
  const view = navByRole[role].some(([id]) => id === page) ? page : HOME[role]
  return <AppContext.Provider value={context}>
    <Shell role={role} user={user} page={view} setPage={navigate} onLogout={logout} pending={pending} collapsed={collapsed} onToggle={toggleSidebar}>
      {view === 'dashboard' && <Dashboard/>}
      {view === 'circulars' && <Circulars key={regulationFocus?.n ?? 0}/>}
      {view === 'review' && <ReviewQueue key={focus?.n ?? 0} initialId={focus?.id ?? null}/>}
      {view === 'actions' && <Actions/>}
      {view === 'audit' && <Audit/>}
      {view === 'sources' && <AdminSources/>}
      {view === 'regulations' && <AdminRegulations key={regulationFocus?.n ?? 0}/>}
      {role === 'admin' && !['sources', 'regulations'].includes(view) && <AdminPage page={view}/>}
      {role !== 'admin' && <button className={`chat-fab ${page === 'review' ? 'above-bar' : ''}`} onClick={() => setChat(!chat)} aria-expanded={chat}><Icon name="sparkle"/><span>Ask Aegis</span></button>}
      {chat && <Chat close={() => setChat(false)}/>}
      <BackgroundJobs jobs={analyses} onDismiss={stopTracking} raised={view === 'review'}/>
      {upload && <UploadModal close={() => setUpload(false)}/>}
    </Shell>
    <Toast toast={toast} onClose={() => setToast(null)}/>
    <CompletionToasts items={finished} onOpen={openRegulation} onClose={dismissFinished} shifted={Boolean(toast)}/>
  </AppContext.Provider>
}
