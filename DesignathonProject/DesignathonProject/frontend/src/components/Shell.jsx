import Icon from './Icon'
import Logo, { Wordmark } from './Logo'
import { navByRole } from '../data/seed'

const WORKSPACE = { officer: 'COMPLIANCE WORKSPACE', action_owner: 'ACTION OWNER WORKSPACE', admin: 'ADMINISTRATION' }

export default function Shell({ role, user, page, setPage, onLogout, children, pending, collapsed, onToggle }) {
  const nav = navByRole[role]
  return <div className={`app-shell ${collapsed ? 'collapsed' : ''}`}>
    <aside>
      <button className="sidebar-toggle" onClick={onToggle} title={collapsed ? 'Expand sidebar' : 'Minimize sidebar'} aria-label={collapsed ? 'Expand sidebar' : 'Minimize sidebar'}><Icon name={collapsed ? 'panelOpen' : 'panelClose'} size={14}/></button>
      <div className="sidebar-brand"><Logo size={36}/><span><Wordmark/></span></div>
      <div className="workspace-label">{WORKSPACE[role]}</div>
      <nav>{nav.map(([id, icon, label]) => <button key={id} title={label} className={page === id ? 'active' : ''} onClick={() => setPage(id)}><Icon name={icon}/><span>{label}</span>{id === 'review' && pending > 0 && <i>{pending}</i>}</button>)}</nav>
      <div className="sidebar-bottom">
        <div className="profile">
          <span className="avatar" title={user.name}>{user.initials}</span>
          <span><b>{user.name}</b><small>{user.title}</small></span>
          <button onClick={onLogout} title="Sign out"><Icon name="logout" size={17}/></button>
        </div>
      </div>
    </aside>
    <section className="main-area">{children}</section>
  </div>
}
