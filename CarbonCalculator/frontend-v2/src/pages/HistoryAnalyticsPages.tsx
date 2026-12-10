import { ChevronLeft, ChevronRight, Edit3, Eye, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../api/client'
import { displayCategory, formatDate, formatKg, formatUnit, humanize, todayInIndia } from '../api/format'
import { useResource } from '../api/useResource'
import type { ActivityRecord, AnalyticsResponse } from '../api/types'
import { Card, EmptyState, ErrorState, LoadingState, PageHeader } from '../components/States'
import { Disclosure } from '../components/Disclosure'

const pageSize = 20
const chartColors = ['#2b8a63', '#80ad8c', '#d2a45e', '#76989a', '#9d7a64', '#72916f', '#b0aa83']
const categories = ['transport', 'electricity', 'lpg', 'natural_gas', 'flight', 'food', 'waste']

export function HistoryPage() {
  const [page, setPage] = useState(1)
  const [category, setCategory] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [editing, setEditing] = useState<ActivityRecord | null>(null)
  const [viewing, setViewing] = useState<ActivityRecord | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const query = useMemo(() => {
    const params = new URLSearchParams({ page: String(page), per_page: String(pageSize) })
    if (category) params.set('category', category)
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    return params
  }, [page, category, startDate, endDate])
  const key = query.toString()
  const result = useResource(key, () => api.activities(query))

  function updateFilter(update: () => void) {
    setPage(1)
    update()
  }

  async function deleteRecord(record: ActivityRecord) {
    setActionError(null)
    const accepted = window.confirm(`Delete this ${displayCategory(record.category)} record from ${formatDate(record.activity_date)}? This cannot be undone.`)
    if (!accepted) return
    try { await api.deleteActivity(record.id); result.reload() }
    catch (reason) { setActionError(reason instanceof Error ? reason.message : 'The record could not be deleted.') }
  }

  return <>
    <PageHeader eyebrow="Your records" title="Activity history" description="Review, filter, edit, or remove dated activity records. Each entry retains its original factor provenance." />
    <Card>
      {actionError && <div className="form-alert" role="alert">{actionError}</div>}
      <div className="filter-bar">
        <label className="field"><span>Category</span><select value={category} onChange={(event) => updateFilter(() => setCategory(event.target.value))}><option value="">All categories</option>{categories.map((item) => <option value={item} key={item}>{displayCategory(item)}</option>)}</select></label>
        <label className="field"><span>From</span><input type="date" value={startDate} onChange={(event) => updateFilter(() => setStartDate(event.target.value))} /></label>
        <label className="field"><span>To</span><input type="date" value={endDate} onChange={(event) => updateFilter(() => setEndDate(event.target.value))} /></label>
      </div>
      {result.loading && <LoadingState label="Loading activity records" />}
      {result.error && <ErrorState message={result.error} onRetry={result.reload} />}
      {result.data && result.data.activities.length === 0 && <EmptyState
        title="No activity records found"
        message={category || startDate || endDate ? 'Try adjusting your filters. No records are added when a search is empty.' : 'Log a dated activity to start your history.'}
        action={category || startDate || endDate
          ? <button className="button button-outline" onClick={() => updateFilter(() => { setCategory(''); setStartDate(''); setEndDate('') })}>Clear filters</button>
          : <Link className="button button-primary" to="/app/activities/new">Log an activity</Link>}
      />}
      {result.data && result.data.activities.length > 0 && <>
        <div className="table-scroll"><table><caption className="sr-only">Dated activity emissions and controls</caption><thead><tr><th>Date</th><th>Activity</th><th>Quantity</th><th>Emissions</th><th>Factor coverage</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>
          {result.data.activities.map((record) => <tr key={record.id}>
            <td>{formatDate(record.activity_date)}</td>
            <td><strong>{displayCategory(record.category)}</strong><small>{humanize(record.activity_type)}</small></td>
            <td>{record.input_quantity} {formatUnit(record.input_unit)}</td>
            <td><strong>{formatKg(record.emissions_kg_co2e)} kg CO₂e</strong></td>
            <td><div className="record-badges">
              {record.is_international_proxy && <span className="pill pill-warning">Proxy</span>}
              {record.emissions_basis === 'co2_only' && <span className="pill pill-danger">CO₂ only</span>}
              {!record.is_international_proxy && record.emissions_basis !== 'co2_only' && <span className="pill pill-emerald">Verified factor</span>}
            </div><small>{record.emission_factor?.factor_id ?? 'No factor applied'}</small></td>
            <td><div className="table-actions"><button className="button-icon" aria-label={`View ${displayCategory(record.category)} record from ${record.activity_date}`} onClick={() => setViewing(record)}><Eye size={16} /></button><button className="button-icon" aria-label={`Edit ${displayCategory(record.category)} record from ${record.activity_date}`} onClick={() => setEditing(record)}><Edit3 size={16} /></button><button className="button-icon danger-icon" aria-label={`Delete ${displayCategory(record.category)} record from ${record.activity_date}`} onClick={() => void deleteRecord(record)}><Trash2 size={16} /></button></div></td>
          </tr>)}
        </tbody></table></div>
        <div className="pagination"><span>{result.data.pagination.total} total records · page {result.data.pagination.page} of {Math.max(result.data.pagination.pages, 1)}</span><div className="pagination-actions"><button className="button button-outline button-small" disabled={page <= 1 || result.loading} onClick={() => setPage((value) => Math.max(1, value - 1))}><ChevronLeft size={15} />Previous</button><button className="button button-outline button-small" disabled={page >= result.data.pagination.pages || result.loading} onClick={() => setPage((value) => value + 1)}>Next<ChevronRight size={15} /></button></div></div>
      </>}
    </Card>
    {editing && <EditActivityDialog record={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); result.reload() }} />}
    {viewing && <ActivityDetailsDialog id={viewing.id} onClose={() => setViewing(null)} />}
  </>
}

function EditActivityDialog({ record, onClose, onSaved }: { record: ActivityRecord; onClose: () => void; onSaved: () => void }) {
  const [amount, setAmount] = useState(record.input_quantity)
  const [date, setDate] = useState(record.activity_date)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const saved = record.calculation_provenance.request
  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [onClose])

  async function save(event: FormEvent) {
    event.preventDefault()
    setError(null)
    const request = saved ? structuredClone(saved) : null
    if (!request || request.mode !== 'activity' || !request.activities[0]) {
      setError('The original calculation inputs are unavailable, so this record cannot be safely edited.')
      return
    }
    request.activities[0].amount = amount
    request.activities[0].activity_date = date
    setBusy(true)
    try { await api.updateActivity(record.id, request); onSaved() }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : 'The activity could not be updated.') }
    finally { setBusy(false) }
  }

  return <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
    <section className="dialog-card" role="dialog" aria-modal="true" aria-labelledby="edit-title">
      <div className="dialog-head"><div><p className="eyebrow">Record #{record.id}</p><h2 id="edit-title">Edit {displayCategory(record.category)}</h2></div><button className="button-icon" onClick={onClose} aria-label="Close dialog">×</button></div>
      <Disclosure>Editing recalculates this record using its original factor, target geography, and calculation options.</Disclosure>
      <form className="form-stack" onSubmit={(event) => void save(event)}>
        <label className="field"><span>Quantity ({formatUnit(record.input_unit)})</span><input type="number" min="0" step="any" value={amount} onChange={(event) => setAmount(event.target.value)} required /></label>
        <label className="field"><span>Activity date</span><input type="date" value={date} max={todayInIndia()} onChange={(event) => setDate(event.target.value)} required /></label>
        {error && <div className="form-alert" role="alert">{error}</div>}
        <div className="form-actions"><button type="button" className="button button-outline" onClick={onClose}>Cancel</button><button className="button button-primary" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button></div>
      </form>
    </section>
  </div>
}

function ActivityDetailsDialog({ id, onClose }: { id: number; onClose: () => void }) {
  const resource = useResource(`activity-detail-${id}`, () => api.activity(id))
  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [onClose])
  const activity = resource.data?.activity
  const provenance = activity?.source_provenance ?? {}
  const publisher = typeof provenance.publisher === 'string' ? provenance.publisher : 'Factor source metadata unavailable'
  const sourceUrl = typeof provenance.source_url === 'string' ? provenance.source_url : null
  return <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
    <section className="dialog-card" role="dialog" aria-modal="true" aria-labelledby="activity-details-title">
      <div className="dialog-head"><div><p className="eyebrow">Record #{id}</p><h2 id="activity-details-title">Activity provenance</h2></div><button className="button-icon" onClick={onClose} aria-label="Close dialog">×</button></div>
      {resource.loading && <LoadingState label="Loading record details" />}
      {resource.error && <ErrorState message={resource.error} onRetry={resource.reload} />}
      {activity && <div className="provenance-details">
        <div><span>Activity</span><strong>{displayCategory(activity.category)} · {humanize(activity.activity_type)}</strong></div>
        <div><span>Date and quantity</span><strong>{formatDate(activity.activity_date)} · {activity.input_quantity} {formatUnit(activity.input_unit)}</strong></div>
        <div><span>Recorded emissions</span><strong>{formatKg(activity.emissions_kg_co2e)} kg CO₂e</strong></div>
        <div><span>Factor</span><strong>{activity.emission_factor?.factor_id ?? 'No factor applied'}</strong></div>
        <div><span>Publisher</span><strong>{publisher}</strong></div>
        <div><span>Factor basis</span><strong>{activity.emissions_basis} · {activity.gas_coverage}</strong></div>
        <div><span>Calculation boundary</span><strong>{activity.calculation_boundary}</strong></div>
        <div><span>Geography</span><strong>Target {activity.target_country} · factor {activity.emission_factor?.geographic_applicability ?? 'not available'}</strong></div>
        {activity.is_international_proxy && <Disclosure tone="warning">This activity used an international proxy factor and is not a country-specific measurement.</Disclosure>}
        {activity.emissions_basis === 'co2_only' && <Disclosure tone="warning">This factor covers CO₂ only. Total greenhouse-gas CO₂e coverage is incomplete.</Disclosure>}
        {sourceUrl && <a className="text-link" href={sourceUrl} target="_blank" rel="noreferrer">Open factor source ↗</a>}
      </div>}
    </section>
  </div>
}

export function AnalyticsPage() {
  const [granularity, setGranularity] = useState<'day' | 'week' | 'month' | 'year'>('month')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [applied, setApplied] = useState({ start: '', end: '' })
  const key = `${granularity}:${applied.start}:${applied.end}`
  const result = useResource<AnalyticsResponse>(key, () => api.analytics(granularity, applied.start || undefined, applied.end || undefined))
  const analytics = result.data

  function applyRange(event: FormEvent) {
    event.preventDefault()
    setApplied({ start: startDate, end: endDate })
  }

  return <>
    <PageHeader eyebrow="Patterns over time" title="Analytics" description="Explore dated activity totals and category trends. Saved annualized estimates are reported separately and never added to these charts." />
    <Card className="analytics-filter-card">
      <form className="analytics-filters" onSubmit={applyRange}>
        <label className="field"><span>Trend interval</span><select value={granularity} onChange={(event) => setGranularity(event.target.value as typeof granularity)}><option value="day">Daily</option><option value="week">Weekly</option><option value="month">Monthly</option><option value="year">Yearly</option></select></label>
        <label className="field"><span>From</span><input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} /></label>
        <label className="field"><span>To</span><input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} /></label>
        <button className="button button-primary" type="submit">Apply range</button>
      </form>
    </Card>
    {result.loading && <LoadingState label="Loading analytics" />}
    {result.error && <ErrorState message={result.error} onRetry={result.reload} />}
    {analytics && <>
      <div className="summary-strip">
        {(['daily', 'weekly', 'monthly', 'yearly'] as const).map((period) => {
          const values = analytics.logged_activity_totals[period]
          return <Card className="summary-tile" key={period}><p>{humanize(period)} logged</p><strong>{formatKg(values.total_kg_co2e)} <small>kg CO₂e</small></strong><span>{values.activity_count} dated record(s)</span></Card>
        })}
        <Card className="summary-tile estimate-tile"><p>Latest annualized estimate</p><strong>{analytics.annual_estimates.latest ? `${formatKg(analytics.annual_estimates.latest.total_kg_co2e_per_year)} ` : '— '}<small>{analytics.annual_estimates.latest ? 'kg CO₂e/year' : 'not calculated'}</small></strong><span>Not included in logged activity totals</span></Card>
      </div>
      <div className="analytics-grid">
        <Card className="chart-card">
          <div className="card-heading"><div><p className="eyebrow">Logged activity</p><h2>Emissions trend</h2></div><span className="pill">kg CO₂e</span></div>
          <p className="chart-subtitle">{formatDate(analytics.history.start_date)} — {formatDate(analytics.history.end_date)} · {humanize(granularity)} buckets</p>
          {analytics.history.trends.length ? <>
            <div className="analytics-chart-wrap" role="img" aria-label="Logged emissions over time; an accessible data table is provided below">
              <ResponsiveContainer width="100%" height="100%"><AreaChart data={analytics.history.trends} margin={{ top: 10, right: 12, bottom: 4, left: 0 }}>
                <defs><linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#27805b" stopOpacity={.2} /><stop offset="95%" stopColor="#27805b" stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid stroke="var(--line)" strokeDasharray="3 5" vertical={false} />
                <XAxis dataKey="period_start" tickFormatter={(value: string) => value.slice(5)} tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} width={48} />
                <Tooltip formatter={(value) => [`${formatKg(Number(value))} kg CO₂e`, 'Logged activity']} labelFormatter={(value) => formatDate(String(value))} />
                <Area type="monotone" dataKey="total_kg_co2e" stroke="#27805b" strokeWidth={2.5} fill="url(#activityFill)" />
              </AreaChart></ResponsiveContainer>
            </div>
            <AccessibleTable title="Emissions trend data" headers={['Period start', 'Logged emissions', 'Records']} rows={analytics.history.trends.map((row) => [formatDate(row.period_start), `${formatKg(row.total_kg_co2e)} kg CO₂e`, String(row.activity_count)])} />
          </> : <EmptyState title="No activity in this date range" message="This chart uses dated records only. Change the range or log an activity; no values are inferred." action={<Link className="button button-primary" to="/app/activities/new">Log an activity</Link>} />}
        </Card>
        <Card className="chart-card">
          <div className="card-heading"><div><p className="eyebrow">Category breakdown</p><h2>Where records are grouped</h2></div></div>
          {analytics.history.category_totals.length ? <>
            <div className="category-chart-wrap" role="img" aria-label="Category emissions chart; an accessible data table is provided below">
              <ResponsiveContainer width="100%" height="100%"><BarChart data={analytics.history.category_totals} layout="vertical" margin={{ left: 6, right: 16, top: 5, bottom: 5 }}>
                <CartesianGrid stroke="var(--line)" strokeDasharray="3 5" horizontal={false} />
                <XAxis type="number" tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="category" tickFormatter={(value: string) => displayCategory(value)} tick={{ fill: 'var(--muted)', fontSize: 11 }} width={105} axisLine={false} tickLine={false} />
                <Tooltip formatter={(value) => [`${formatKg(Number(value))} kg CO₂e`, 'Logged activity']} />
                <Bar dataKey="total_kg_co2e" radius={[0, 5, 5, 0]} maxBarSize={24}>{analytics.history.category_totals.map((entry, index) => <Cell key={entry.category} fill={chartColors[index % chartColors.length]} />)}</Bar>
              </BarChart></ResponsiveContainer>
            </div>
            <AccessibleTable title="Category emissions data" headers={['Category', 'Logged emissions', 'Records']} rows={analytics.history.category_totals.map((row) => [displayCategory(row.category), `${formatKg(row.total_kg_co2e)} kg CO₂e`, String(row.activity_count)])} />
          </> : <EmptyState title="No categories to compare" message="Category totals appear after dated activity is logged." action={<Link className="button button-primary" to="/app/activities/new">Log an activity</Link>} />}
        </Card>
      </div>
      <Disclosure tone={analytics.history.incomplete_gas_coverage_activity_count ? 'warning' : 'info'}>
        {analytics.history.proxy_activity_count} record(s) used international proxy factors. {analytics.history.incomplete_gas_coverage_activity_count} record(s) used CO₂-only factors with incomplete total-CO₂e gas coverage. These counts apply to the selected history range.
      </Disclosure>
      <Card className="coverage-panel">
        <div className="card-heading"><div><p className="eyebrow">Factor coverage</p><h2>Availability for your target geography</h2></div></div>
        <CoverageSummary coverage={analytics.coverage} />
      </Card>
    </>}
  </>
}

function CoverageSummary({ coverage }: { coverage: Record<string, unknown> }) {
  const target = typeof coverage.target_country === 'string' ? coverage.target_country : '—'
  const unavailable = Array.isArray(coverage.unavailable_categories) ? coverage.unavailable_categories.filter((item): item is string => typeof item === 'string') : []
  const proxies = Array.isArray(coverage.proxy_categories) ? coverage.proxy_categories.filter((item): item is string => typeof item === 'string') : []
  return <div className="coverage-summary">
    <p>Selected target country: <strong>{target}</strong></p>
    {proxies.length > 0 && <p>Categories with proxy factors: {proxies.map(displayCategory).join(', ')}. These are not country-specific measurements.</p>}
    {unavailable.length > 0 && <p>Factor unavailable for: {unavailable.map(displayCategory).join(', ')}. Unavailable does not mean zero emissions.</p>}
    {proxies.length === 0 && unavailable.length === 0 && <p>Review the factor source and boundary for each record before interpreting the totals.</p>}
  </div>
}

function AccessibleTable({ title, headers, rows }: { title: string; headers: string[]; rows: string[][] }) {
  return <details className="chart-data-table"><summary>View chart data as a table</summary><div className="table-scroll"><table><caption>{title}</caption><thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={`${row[0]}-${index}`}>{row.map((cell, cellIndex) => <td key={`${cellIndex}-${cell}`}>{cell}</td>)}</tr>)}</tbody></table></div></details>
}
