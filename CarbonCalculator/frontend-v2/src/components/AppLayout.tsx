import {
  Activity, BarChart3, Bot, Calculator, ChevronDown, CircleHelp, ClipboardList,
  Compass, Leaf, Lightbulb, LogOut, Menu, Moon, Plus, Sun, UserRound, X,
} from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { useTheme } from '../auth/useTheme'

const navigation = [
  { to: '/app/dashboard', label: 'Overview', icon: Compass, end: true },
  { to: '/app/calculator', label: 'Annual calculator', icon: Calculator },
  { to: '/app/activities/new', label: 'Log activity', icon: Plus },
  { to: '/app/history', label: 'Activity history', icon: ClipboardList },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/app/recommendations', label: 'Recommendations', icon: Lightbulb },
  { to: '/app/assistant', label: 'Eco Assistant', icon: Bot },
]

export function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const { user, signOut } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const navigate = useNavigate()

  async function handleSignOut() {
    try {
      await signOut()
      navigate('/login', { replace: true })
    } catch {
      setProfileOpen(false)
    }
  }

  return (
    <div className="workspace">
      <button className="mobile-menu button-icon" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
        {menuOpen ? <X size={20} /> : <Menu size={20} />}
      </button>
      {menuOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`} aria-label="Main navigation">
        <Link className="brand" to="/app/dashboard" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark"><Leaf size={19} aria-hidden="true" /></span><span>ecotrack<span className="brand-dot">.</span></span>
        </Link>
        <p className="nav-caption">Workspace</p>
        <nav className="side-nav">
          {navigation.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-item ${isActive ? 'nav-item-active' : ''}`} onClick={() => setMenuOpen(false)}>
              <Icon size={18} aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <Link className="nav-item" to="/methodology" onClick={() => setMenuOpen(false)}><CircleHelp size={18} /><span>Methodology & sources</span></Link>
          <Link className="nav-item" to="/about" onClick={() => setMenuOpen(false)}><Activity size={18} /><span>About EcoTrack</span></Link>
          <div className="sidebar-note"><span className="online-dot" /><span>Measurements with context</span></div>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <div className="topbar-crumb"><span>Personal workspace</span><ChevronDown size={14} /></div>
          <div className="topbar-actions">
            <button className="button-icon" onClick={toggleTheme} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}>
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <div className="profile-menu-wrap">
              <button className="profile-trigger" aria-expanded={profileOpen} onClick={() => setProfileOpen((open) => !open)}>
                <span className="avatar">{user?.name?.slice(0, 1).toUpperCase() ?? 'E'}</span>
                <span className="profile-trigger-name">{user?.name}</span><ChevronDown size={15} />
              </button>
              {profileOpen && <div className="profile-menu">
                <Link to="/app/profile" onClick={() => setProfileOpen(false)}><UserRound size={16} />Profile & appearance</Link>
                <button onClick={() => void handleSignOut()}><LogOut size={16} />Sign out</button>
              </div>}
            </div>
          </div>
        </header>
        <main className="workspace-content"><Outlet /></main>
        <footer className="workspace-footer"><span>EcoTrack · Transparent carbon accounting</span><Link to="/methodology">How measurements work</Link></footer>
      </div>
    </div>
  )
}
