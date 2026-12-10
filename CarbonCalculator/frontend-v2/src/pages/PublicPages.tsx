import { motion } from 'motion/react'
import {
  ArrowDownRight, ArrowRight, BarChart3, Check, ChevronRight, Leaf,
  LockKeyhole, Mail, ShieldCheck, Sparkles, Sprout,
} from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api/client'
import { formatFactorUnit } from '../api/format'
import type { FactorCatalog } from '../api/types'
import { useAuth } from '../auth/useAuth'
import { PageHeader } from '../components/States'

function PublicHeader() {
  const { state } = useAuth()
  return (
    <header className="public-header">
      <Link to="/" className="brand"><span className="brand-mark"><Leaf size={19} /></span><span>ecotrack<span className="brand-dot">.</span></span></Link>
      <nav className="public-nav" aria-label="Main navigation"><a href="#platform">Platform</a><Link to="/methodology">Methodology</Link><Link to="/about">About</Link></nav>
      <div className="public-actions">
        {state === 'authenticated'
          ? <Link className="button button-primary button-small" to="/app/dashboard">Open workspace <ArrowRight size={15} /></Link>
          : <><Link className="button button-quiet button-small" to="/login">Sign in</Link><Link className="button button-primary button-small" to="/register">Get started <ArrowRight size={15} /></Link></>}
      </div>
    </header>
  )
}

export function LandingPage() {
  return (
    <div className="public-page">
      <PublicHeader />
      <main>
        <section className="landing-hero">
          <div className="hero-copy">
            <p className="eyebrow"><span className="eyebrow-dot" /> Climate data, made personal</p>
            <h1>Understand your footprint.<br /><span>Choose your next step.</span></h1>
            <p className="hero-description">Track everyday activity, explore the factors behind your estimate, and see where your data has gaps. Clear measurements make more useful decisions.</p>
            <div className="hero-actions"><Link className="button button-primary button-large" to="/register">Create your account <ArrowRight size={17} /></Link><Link className="button button-outline button-large" to="/methodology">Explore the methodology</Link></div>
            <div className="hero-assurance"><span><ShieldCheck size={16} /> Factor sources shown</span><span><Check size={16} /> Estimates kept distinct</span></div>
          </div>
          <motion.div className="hero-art" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, ease: 'easeOut' }}>
            <div className="hero-panel">
              <div className="hero-panel-head"><div><p className="eyebrow">Your activity, clearly</p><h2>One view. No guesswork.</h2></div><span className="hero-panel-icon"><BarChart3 size={20} /></span></div>
              <div className="illustration-chart" aria-label="Illustration of activity categories, not user data">
                <div className="chart-axis"><span>Activity emissions</span><span>Category view</span></div>
                {['Transport', 'Electricity', 'Household fuels', 'Other activity'].map((label, index) => <div className="illustration-row" key={label}><span>{label}</span><i style={{ width: `${66 - index * 14}%` }} /></div>)}
              </div>
              <div className="hero-panel-foot"><div><span className="legend-dot legend-emerald" /> Logged activity</div><div><span className="legend-dot legend-sage" /> Factor coverage shown</div></div>
              <p className="illustration-caption">Illustrative interface · No personal data shown</p>
            </div>
            <div className="floating-note"><span className="note-icon"><Sparkles size={16} /></span><span>Evidence before estimates</span><ArrowDownRight size={16} /></div>
          </motion.div>
        </section>
        <section className="trust-strip" aria-label="Product principles"><span>Built around clarity</span><span><Check size={15} /> Source-aware factors</span><span><Check size={15} /> Your records stay yours</span><span><Check size={15} /> No unsupported savings claims</span></section>
        <section id="platform" className="feature-section">
          <div className="section-intro"><p className="eyebrow">A better picture of impact</p><h2>Small steps start with<br />reliable information.</h2><p>EcoTrack helps you record, understand, and review supported emissions data without hiding assumptions.</p></div>
          <div className="feature-grid">
            <article className="feature-card"><span className="feature-icon"><BarChart3 size={19} /></span><h3>See your activity</h3><p>Review dated emissions by category and time period. Annualized estimates stay separate.</p></article>
            <article className="feature-card"><span className="feature-icon"><ShieldCheck size={19} /></span><h3>Inspect the method</h3><p>Explore factor publishers, units, geographic applicability, boundaries, and gas coverage.</p></article>
            <article className="feature-card"><span className="feature-icon"><Sprout size={19} /></span><h3>Find a next step</h3><p>Get recommendations tied to recorded categories, with projections labeled as projections.</p></article>
          </div>
        </section>
        <section className="closing-cta"><div><p className="eyebrow">Start with what you know</p><h2>Build a clearer picture, one activity at a time.</h2></div><Link to="/register" className="button button-light button-large">Get started <ChevronRight size={17} /></Link></section>
      </main>
      <PublicFooter />
    </div>
  )
}

function PublicFooter() {
  return <footer className="public-footer"><Link to="/" className="brand"><span className="brand-mark"><Leaf size={17} /></span><span>ecotrack<span className="brand-dot">.</span></span></Link><span>Measure transparently. Improve thoughtfully.</span><div><Link to="/methodology">Methodology</Link><Link to="/about">About</Link></div></footer>
}

export function LoginPage() {
  const { signIn, state, error: sessionError } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const registered = (location.state as { registered?: boolean } | null)?.registered
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setMessage(null)
    try {
      await signIn(email, password)
      const target = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname
      navigate(target?.startsWith('/app') ? target : '/app/dashboard', { replace: true })
    } catch (reason) {
      setMessage(reason instanceof ApiError ? reason.message : 'Unable to sign in. Please try again.')
    } finally { setBusy(false) }
  }

  return <AuthPageShell><div className="auth-heading"><span className="auth-symbol"><Leaf size={22} /></span><p className="eyebrow">Welcome back</p><h1>Sign in to EcoTrack</h1><p>Your activity history and insights, in one place.</p></div>
    {registered && <div className="form-alert form-success" role="status">Account created. Sign in to continue.</div>}
    {(message || (state === 'anonymous' && sessionError)) && <div className="form-alert" role="alert">{message ?? sessionError}</div>}
    <form className="form-stack" onSubmit={(event) => void submit(event)}>
      <label className="field"><span>Email address</span><span className="input-wrap"><Mail size={17} /><input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></span></label>
      <label className="field"><span>Password</span><span className="input-wrap"><LockKeyhole size={17} /><input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></span></label>
      <button className="button button-primary button-full" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'} <ArrowRight size={16} /></button>
    </form><p className="auth-switch">New to EcoTrack? <Link to="/register">Create an account</Link></p>
  </AuthPageShell>
}

export function RegisterPage() {
  const { signUp } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setMessage(null)
    try {
      await signUp(name, email, password)
      navigate('/login', { replace: true, state: { registered: true } })
    } catch (reason) {
      setMessage(reason instanceof ApiError ? reason.message : 'Unable to create your account. Please try again.')
    } finally { setBusy(false) }
  }

  return <AuthPageShell><div className="auth-heading"><span className="auth-symbol"><Leaf size={22} /></span><p className="eyebrow">A thoughtful starting point</p><h1>Create your account</h1><p>Start recording activity with clear sources and assumptions.</p></div>
    {message && <div className="form-alert" role="alert">{message}</div>}
    <form className="form-stack" onSubmit={(event) => void submit(event)}>
      <label className="field"><span>Name</span><input type="text" autoComplete="name" maxLength={120} value={name} onChange={(event) => setName(event.target.value)} required /></label>
      <label className="field"><span>Email address</span><input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
      <label className="field"><span>Password</span><input type="password" autoComplete="new-password" minLength={12} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} required /><small>Use at least 12 characters.</small></label>
      <button className="button button-primary button-full" disabled={busy}>{busy ? 'Creating account…' : 'Create account'} <ArrowRight size={16} /></button>
    </form><p className="auth-switch">Already registered? <Link to="/login">Sign in</Link></p>
  </AuthPageShell>
}

function AuthPageShell({ children }: { children: ReactNode }) {
  return <div className="auth-layout"><aside className="auth-aside"><Link to="/" className="brand"><span className="brand-mark"><Leaf size={19} /></span><span>ecotrack<span className="brand-dot">.</span></span></Link><div className="auth-aside-copy"><p className="eyebrow">A clearer climate picture</p><h2>Data you can understand.<br />Choices you can make.</h2><p>Review your own records, factor sources, and the assumptions behind every estimate.</p></div><Link to="/methodology" className="auth-aside-link">Read about our methodology <ArrowRight size={15} /></Link></aside><main className="auth-main"><div className="auth-top-link"><Link to="/">← Back to home</Link></div><div className="auth-card">{children}</div></main></div>
}

export function AboutPage() {
  return <PublicDocument title="About EcoTrack" eyebrow="Project information" description="EcoTrack is designed to make personal activity emissions easier to record and interpret, while showing the limits of available data.">
    <div className="document-grid">
      <article className="document-card"><span className="feature-icon"><Leaf size={18} /></span><h2>Our purpose</h2><p>Help people organize dated activity records and understand supported emissions calculations with visible sources and boundaries.</p></article>
      <article className="document-card"><span className="feature-icon"><ShieldCheck size={18} /></span><h2>Our approach</h2><p>Use verified catalog factors where available, disclose proxy use, and describe unavailable coverage instead of treating missing data as zero.</p></article>
      <article className="document-card"><span className="feature-icon"><BarChart3 size={18} /></span><h2>What it is not</h2><p>EcoTrack is not a full lifecycle assessment or a promise of environmental impact. A projected reduction is a modeled scenario, not an achieved result.</p></article>
    </div>
  </PublicDocument>
}

export function MethodologyPage() {
  return <PublicDocument title="Methodology & sources" eyebrow="Transparent by design" description="Calculation availability, factor provenance, geographic applicability, and system boundaries are part of the result—not footnotes.">
    <div className="methodology-list">
      <article><span>01</span><div><h2>Activity quantity × factor</h2><p>For supported inputs, the backend validates category, activity type, unit, factor, and geography before calculating. Some activity types have additional allocation rules.</p></div></article>
      <article><span>02</span><div><h2>Dated activity is not an annual estimate</h2><p>Dated records represent logged activity emissions in kg CO₂e. Annualized estimates apply a selected frequency and are expressed in kg CO₂e/year; they are stored and shown separately.</p></div></article>
      <article><span>03</span><div><h2>Factor sources and boundaries</h2><p>Factor records include publisher, year, version, gas coverage, boundary, geography, and source references. Coverage is specific to the selected factor and activity.</p></div></article>
      <article><span>04</span><div><h2>Proxy and incomplete coverage</h2><p>Where a factor is explicitly allowed as an international proxy, the result says so. A proxy is not a country-specific measurement. CO₂-only factors have incomplete total-CO₂e gas coverage.</p></div></article>
      <article><span>05</span><div><h2>Projected versus achieved reductions</h2><p>A projection is calculated only where compatible verified factors and assumptions support a comparison. EcoTrack does not call it achieved without a measured post-action activity comparison.</p></div></article>
    </div><FactorSourceBrowser />
  </PublicDocument>
}

function FactorSourceBrowser() {
  const [catalog, setCatalog] = useState<FactorCatalog | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  async function load() {
    setLoading(true)
    setError(null)
    try { setCatalog(await api.factors()) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load factor catalog.') }
    finally { setLoading(false) }
  }
  return <section className="factor-browser">
    <div className="section-heading-row"><div><p className="eyebrow">Live from the backend</p><h2>Emission factor catalog</h2><p>Source details are loaded from the public factor API.</p></div><button className="button button-outline" onClick={() => void load()} disabled={loading}>{loading ? 'Loading…' : 'Load factor sources'}</button></div>
    {error && <div className="form-alert" role="alert">{error}</div>}
    {catalog && <div className="table-scroll"><table><caption className="sr-only">Available emission factors and sources</caption><thead><tr><th>Activity</th><th>Factor</th><th>Geography</th><th>Coverage</th><th>Source</th></tr></thead><tbody>
      {catalog.factors.map((factor) => <tr key={factor.factor_id}><td><strong>{humanize(factor.activity_type)}</strong><small>{factor.category}</small></td><td>{factor.factor_value} {formatFactorUnit(factor.factor_unit)}</td><td>{factor.geography}{factor.proxy_for.length > 0 && <small>Proxy allowed for {factor.proxy_for.join(', ')}</small>}</td><td>{factor.emissions_basis === 'co2_only' ? <span className="pill pill-danger">CO₂ only · incomplete</span> : factor.emissions_basis}<small>{factor.gas_coverage}</small></td><td>{factor.source.url ? <a href={factor.source.url} target="_blank" rel="noreferrer">{factor.source.publisher ?? 'Source'} ↗</a> : 'Not provided'}</td></tr>)}
    </tbody></table></div>}
    {catalog && <p className="catalog-meta">Dataset {catalog.dataset_version} · Sources reviewed {catalog.last_source_reviewed} · Unavailable factor entries: {catalog.unavailable_factors.length}</p>}
    {catalog && catalog.unavailable_factors.length > 0 && <details className="coverage-details unavailable-list"><summary>Unavailable factor coverage by geography</summary><ul>{catalog.unavailable_factors.map((item, index) => <li key={`${item.geography}-${item.category}-${index}`}><strong>{item.category} · {item.geography}:</strong> {item.reason}</li>)}</ul></details>}
  </section>
}

export function NotFoundPage() {
  return <div className="not-found"><span className="not-found-code">404</span><h1>This page isn’t in your path.</h1><p>The address may have changed, or the page may not exist.</p><Link className="button button-primary" to="/">Return to EcoTrack <ArrowRight size={16} /></Link></div>
}

function PublicDocument({ title, eyebrow, description, children }: { title: string; eyebrow: string; description: string; children: ReactNode }) {
  return <div className="public-page"><PublicHeader /><main className="document-main"><PageHeader eyebrow={eyebrow} title={title} description={description} />{children}</main><PublicFooter /></div>
}

function humanize(value: string) {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}
