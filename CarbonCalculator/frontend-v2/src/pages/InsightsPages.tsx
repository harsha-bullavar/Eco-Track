import { Bot, CheckCircle2, ExternalLink, Leaf, Moon, Send, ShieldCheck, Sun } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { formatDate, formatKg, displayCategory } from '../api/format'
import { useAuth } from '../auth/useAuth'
import { useTheme } from '../auth/useTheme'
import { useResource } from '../api/useResource'
import type { ChatResponse, RecommendationResponse } from '../api/types'
import { Card, ErrorState, LoadingState, PageHeader } from '../components/States'
import { Disclosure } from '../components/Disclosure'

export function RecommendationsPage() {
  const result = useResource<RecommendationResponse>('personal-recommendations', api.recommendations)
  const data = result.data
  const onboarding = data?.recommendations.length === 1 && data.recommendations[0]?.category === 'onboarding'

  return <>
    <PageHeader eyebrow="Evidence-based guidance" title="Personal recommendations" description="Ranked from your dated activity records. Annualized estimates are not included; missing activity or factor coverage is not treated as zero." />
    {result.loading && <LoadingState label="Ranking your activity" />}
    {result.error && <ErrorState message={result.error} onRetry={result.reload} />}
    {data && <>
      {onboarding && <div className="recommendation-onboarding">
        <Disclosure>There are no dated records yet. Start by logging an activity; recommendations will use recorded categories, not annualized estimates.</Disclosure>
        <Link className="button button-primary" to="/app/activities/new">Log your first activity</Link>
      </div>}
      {!onboarding && data.coverage.notice && <Disclosure>{data.coverage.notice}</Disclosure>}
      <div className="recommendation-list">
        {data.recommendations.map((item) => <Card className="recommendation-card" key={`${item.category}-${item.priority_rank}`}>
          <div className="recommendation-top">
            <div className="recommendation-rank">{String(item.priority_rank).padStart(2, '0')}</div>
            <div className="recommendation-title"><div className="recommendation-labels"><span className="pill">{displayCategory(item.category)}</span><span className={`pill priority-${item.priority}`}>{item.priority} priority</span></div><h2>{item.title}</h2><p>{item.description}</p></div>
          </div>
          <div className="recommendation-reason"><strong>Why this appears</strong><p>{item.reasoning}</p></div>
          <div className="recommendation-action"><CheckCircle2 size={17} /><div><strong>Suggested action</strong><p>{item.suggested_action}</p></div></div>
          <div className="reduction-panel">
            <div><p className="eyebrow">Potential reduction</p>
              {item.estimated_reduction.status === 'projected' && item.estimated_reduction.amount_kg_co2e !== null
                ? <strong>{formatKg(item.estimated_reduction.amount_kg_co2e)} kg CO₂e <span>projected</span></strong>
                : <strong className="reduction-unavailable">Not quantified</strong>}
              <p>{item.estimated_reduction.reason}</p>
              {item.estimated_reduction.assumptions.length > 0 && <details><summary>Projection assumptions</summary><ul>{item.estimated_reduction.assumptions.map((assumption) => <li key={assumption}>{assumption}</li>)}</ul></details>}
            </div>
            <div className="achieved-status"><ShieldCheck size={17} /><span><strong>Achieved reduction</strong><small>{item.actual_achieved_reduction.status === 'not_measured' ? 'Not measured' : 'Not available'}</small></span></div>
          </div>
          <div className="recommendation-meta">
            <span>{item.data.activity_count} dated record(s)</span>
            {item.data.share_of_logged_emissions_percent !== null && <span>{item.data.share_of_logged_emissions_percent.toFixed(1)}% of logged activity emissions</span>}
            {item.data.proxy_activity_count > 0 && <span className="pill pill-warning">{item.data.proxy_activity_count} proxy record(s)</span>}
            {item.data.incomplete_gas_coverage_activity_count > 0 && <span className="pill pill-danger">{item.data.incomplete_gas_coverage_activity_count} CO₂-only record(s)</span>}
          </div>
          {item.disclosures.length > 0 && <Disclosure tone="warning">{item.disclosures.join(' ')}</Disclosure>}
          {item.source_metadata.length > 0 && <details className="sources-details"><summary>Factor sources ({item.source_metadata.length})</summary><ul>{item.source_metadata.map((source, index) => {
            const url = typeof source.source_url === 'string' ? source.source_url : null
            const publisher = typeof source.publisher === 'string' ? source.publisher : 'Emission factor source'
            const factorId = typeof source.factor_id === 'string' ? source.factor_id : ''
            return <li key={`${factorId}-${index}`}><span>{publisher}{factorId && ` · ${factorId}`}</span>{url && <a href={url} target="_blank" rel="noreferrer" aria-label={`Open ${publisher} source`}><ExternalLink size={14} /></a>}</li>
          })}</ul></details>}
        </Card>)}
      </div>
      {Object.entries(data.coverage.by_target_country).length > 0 && <Card className="coverage-panel"><p className="eyebrow">Data coverage</p><h2>Coverage by target country</h2>
        {Object.entries(data.coverage.by_target_country).map(([country, raw]) => <CoverageBlock key={country} country={country} value={raw} />)}
      </Card>}
      <p className="methodology-link-row"><Link className="text-link" to="/methodology">How recommendations are calculated <span aria-hidden="true">→</span></Link></p>
    </>}
  </>
}

function CoverageBlock({ country, value }: { country: string; value: unknown }) {
  if (!value || typeof value !== 'object') return null
  const coverage = value as Record<string, unknown>
  const unavailable = Array.isArray(coverage.unavailable_categories) ? coverage.unavailable_categories.filter((item): item is string => typeof item === 'string') : []
  const proxy = Array.isArray(coverage.proxy_categories) ? coverage.proxy_categories.filter((item): item is string => typeof item === 'string') : []
  return <div className="coverage-country"><strong>{country}</strong>
    {proxy.length > 0 && <span>Proxy available: {proxy.map(displayCategory).join(', ')}</span>}
    {unavailable.length > 0 && <span>Unavailable: {unavailable.map(displayCategory).join(', ')}</span>}
    {proxy.length === 0 && unavailable.length === 0 && <span>See factor metadata for applicable categories.</span>}
  </div>
}

interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  text: string
  response?: ChatResponse
}

export function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [message, setMessage] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send(text: string) {
    const trimmed = text.trim()
    if (!trimmed || sending) return
    const userMessage: ChatMessage = { id: Date.now(), role: 'user', text: trimmed }
    setMessages((current) => [...current, userMessage])
    setMessage('')
    setSending(true)
    setError(null)
    try {
      const response = await api.chat(trimmed)
      setMessages((current) => [...current, {
        id: Date.now() + 1,
        role: 'assistant',
        text: response.reply,
        response,
      }])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Eco Assistant could not respond. Please retry.')
      setMessage(trimmed)
    } finally { setSending(false) }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    void send(message)
  }

  return <>
    <PageHeader eyebrow="Rule-based sustainability assistant" title="Eco Assistant" description="Ask about your own logged activity, calculation methods, or general sustainability guidance. Conversations stay in this page’s memory only." />
    <div className="assistant-layout">
      <Card className="assistant-card">
        <div className="assistant-header"><span className="assistant-icon"><Bot size={19} /></span><div><strong>Eco Assistant</strong><small>Structured, source-aware responses</small></div><span className="pill pill-emerald">Rule-based</span></div>
        <div className="chat-messages" aria-live="polite">
          {messages.length === 0 && <div className="assistant-welcome"><span className="assistant-welcome-icon"><Leaf size={22} /></span><h2>What would you like to understand?</h2><p>I can summarize your dated activity, explain factor sources, or offer supported recommendations. I won’t infer missing user data.</p><div className="prompt-chips">
            {['Show my weekly activity summary.', 'Which category was highest this month?', 'How do emission factors work?'].map((prompt) => <button key={prompt} onClick={() => void send(prompt)} disabled={sending}>{prompt}</button>)}
          </div></div>}
          {messages.map((entry) => <article className={`chat-message chat-${entry.role}`} key={entry.id}>
            <div className="chat-avatar" aria-hidden="true">{entry.role === 'assistant' ? <Leaf size={15} /> : 'You'}</div>
            <div className="chat-bubble"><p>{entry.text}</p>
              {entry.response?.requires_authentication && <Link className="text-link" to="/login">Sign in to view your activity</Link>}
              {entry.response?.source_metadata.length ? <ul className="chat-sources">{entry.response.source_metadata.map((source, index) => {
                const url = typeof source.source_url === 'string' ? source.source_url : null
                const label = typeof source.publisher === 'string' ? source.publisher : typeof source.title === 'string' ? source.title : 'Source metadata'
                return <li key={`${label}-${index}`}>{url ? <a href={url} target="_blank" rel="noreferrer">{label} ↗</a> : label}</li>
              })}</ul> : null}
              {entry.response?.suggested_follow_ups.length ? <div className="followups">{entry.response.suggested_follow_ups.slice(0, 2).map((question) => <button key={question} onClick={() => void send(question)} disabled={sending}>{question}</button>)}</div> : null}
            </div>
          </article>)}
          {sending && <div className="chat-pending" role="status">Eco Assistant is preparing a response…</div>}
        </div>
        {error && <div className="form-alert assistant-error" role="alert">{error}</div>}
        <form className="chat-form" onSubmit={submit}>
          <label htmlFor="assistant-message" className="sr-only">Ask Eco Assistant</label>
          <textarea id="assistant-message" value={message} maxLength={500} rows={2} placeholder="Ask about your activity or a sustainability topic…" onChange={(event) => setMessage(event.target.value)} />
          <div className="chat-form-foot"><span>{message.length}/500 · No transcript is saved here</span><button className="button button-primary button-small" disabled={sending || !message.trim()}>Send <Send size={15} /></button></div>
        </form>
      </Card>
      <aside className="assistant-side">
        <Card><p className="eyebrow">What it can do</p><ul className="assistant-capabilities"><li><CheckCircle2 size={16} />Summarize your dated records</li><li><CheckCircle2 size={16} />Explain units and factor provenance</li><li><CheckCircle2 size={16} />Separate estimates from activity</li><li><CheckCircle2 size={16} />Disclose gaps and proxy factors</li></ul></Card>
        <Disclosure tone="warning">Eco Assistant is a deterministic, rule-based assistant, not a generative AI model. It does not invent missing activity or emissions values.</Disclosure>
      </aside>
    </div>
  </>
}

export function ProfilePage() {
  const { user, signOut } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const [message, setMessage] = useState<string | null>(null)

  async function logout() {
    try { await signOut(); window.location.assign('/login') }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : 'Could not sign out. Please retry.') }
  }

  return <>
    <PageHeader eyebrow="Your account" title="Profile & appearance" description="Account details are provided by the signed-in Flask session. Profile edits are not supported by the current backend." />
    <div className="profile-grid">
      <Card><div className="profile-card-heading"><span className="avatar avatar-large">{user?.name.slice(0, 1).toUpperCase()}</span><div><h2>{user?.name}</h2><p>{user?.email}</p></div></div>
        <dl className="profile-details"><div><dt>Account created</dt><dd>{user?.created_at ? formatDate(user.created_at) : '—'}</dd></div><div><dt>Authentication</dt><dd>Server-verified session</dd></div><div><dt>Profile editing</dt><dd>Not available</dd></div></dl>
        <Disclosure>Your credentials and session are managed by the backend. This page does not store passwords or session data in browser storage.</Disclosure>
        {message && <div className="form-alert" role="alert">{message}</div>}
        <button className="button button-outline profile-signout" onClick={() => void logout()}>Sign out</button>
      </Card>
      <Card><p className="eyebrow">Appearance</p><h2>Choose your workspace theme</h2><p>This preference is stored locally on this device. It contains no account or activity data.</p>
        <div className="theme-choice-row">
          <button className={`theme-option ${theme === 'light' ? 'theme-option-active' : ''}`} onClick={() => theme === 'dark' && toggleTheme()} aria-pressed={theme === 'light'}><Sun size={18} /><span><strong>Light</strong><small>Soft neutral surfaces</small></span></button>
          <button className={`theme-option ${theme === 'dark' ? 'theme-option-active' : ''}`} onClick={() => theme === 'light' && toggleTheme()} aria-pressed={theme === 'dark'}><Moon size={18} /><span><strong>Dark</strong><small>Low-light workspace</small></span></button>
        </div>
      </Card>
    </div>
  </>
}
