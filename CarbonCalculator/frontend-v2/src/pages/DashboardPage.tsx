import { motion } from 'motion/react'
import { ArrowRight, CalendarDays, Leaf, Plus, ShieldCheck } from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { useResource } from '../api/useResource'
import { displayCategory, formatDate, formatKg } from '../api/format'
import { Card, EmptyState, ErrorState, LoadingState, PageHeader } from '../components/States'
import { Disclosure } from '../components/Disclosure'
import type { AnalyticsResponse } from '../api/types'

const chartColors = ['#2b8a63', '#80ad8c', '#d2a45e', '#76989a', '#9d7a64', '#72916f', '#b0aa83']

export function DashboardPage() {
  const { user } = useAuth()
  const resource = useResource<AnalyticsResponse>('dashboard-analytics', () => api.analytics('week'))
  const analytics = resource.data
  const weekly = analytics?.logged_activity_totals.weekly
  const yearly = analytics?.logged_activity_totals.yearly
  const history = analytics?.history
  const estimate = analytics?.annual_estimates.latest
  const categories = history?.category_totals ?? []
  const trends = history?.trends ?? []
  const hasActivity = (history?.activity_count ?? 0) > 0

  return (
    <>
      <PageHeader
        eyebrow="Your climate workspace"
        title={`Good to see you${user?.name ? `, ${user.name.split(' ')[0]}` : ''}.`}
        description="A clear view of your recorded activity, annual estimates, and factor coverage."
        action={<Link className="button button-primary" to="/app/activities/new"><Plus size={17} />Log activity</Link>}
      />
      {resource.loading && <LoadingState label="Loading your dashboard" />}
      {resource.error && <ErrorState message={resource.error} onRetry={resource.reload} />}
      {analytics && (
        <motion.div className="dashboard-stack" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.22 }}>
          <div className="metric-grid">
            <Card className="metric-card">
              <div className="metric-top"><span className="metric-icon"><Leaf size={18} /></span><span className="metric-period">This week</span></div>
              <p className="metric-label">Logged activity emissions</p>
              <strong>{formatKg(weekly?.total_kg_co2e ?? 0)} <span>kg CO₂e</span></strong>
              <small>{weekly?.activity_count ?? 0} dated record(s) · estimates excluded</small>
            </Card>
            <Card className="metric-card">
              <div className="metric-top"><span className="metric-icon metric-icon-blue"><CalendarDays size={18} /></span><span className="metric-period">This year</span></div>
              <p className="metric-label">Logged activity emissions</p>
              <strong>{formatKg(yearly?.total_kg_co2e ?? 0)} <span>kg CO₂e</span></strong>
              <small>{yearly?.activity_count ?? 0} dated record(s) · through {formatDate(analytics.as_of_date)}</small>
            </Card>
            <Card className="metric-card metric-estimate">
              <div className="metric-top"><span className="metric-icon metric-icon-amber"><ShieldCheck size={18} /></span><span className="metric-period">Separate measure</span></div>
              <p className="metric-label">Latest annualized estimate</p>
              {estimate ? <>
                <strong>{formatKg(estimate.total_kg_co2e_per_year)} <span>kg CO₂e/year</span></strong>
                <small>Saved {formatDate(estimate.created_at)} · not included in activity totals</small>
              </> : <>
                <strong className="metric-unavailable">Not calculated</strong>
                <small>No saved annualized estimate yet.</small>
              </>}
            </Card>
          </div>

          <Disclosure tone={analytics.history.incomplete_gas_coverage_activity_count ? 'warning' : 'info'}>
            {analytics.history.proxy_activity_count > 0 && <span>{analytics.history.proxy_activity_count} record(s) use international proxy factors. </span>}
            {analytics.history.incomplete_gas_coverage_activity_count > 0 && <span>{analytics.history.incomplete_gas_coverage_activity_count} record(s) have CO₂-only gas coverage; total CO₂e coverage is incomplete. </span>}
            {analytics.history.proxy_activity_count === 0 && analytics.history.incomplete_gas_coverage_activity_count === 0 && 'Factor coverage and geography are provided with individual records and in the methodology.'}
            {' '}Unrecorded categories and unavailable factor coverage are unknown, not zero.
          </Disclosure>

          {!hasActivity ? (
            <Card><EmptyState title="Your activity timeline is ready" message="There are no dated activity records in the current analytics window. Add a real activity to start building your personal history." action={<Link to="/app/activities/new" className="button button-primary">Log your first activity <ArrowRight size={16} /></Link>} /></Card>
          ) : (
            <div className="dashboard-chart-grid">
              <Card className="chart-card">
                <div className="card-heading"><div><p className="eyebrow">Dated records</p><h2>Activity trend</h2></div><Link className="text-link" to="/app/analytics">Details <ArrowRight size={14} /></Link></div>
                <p className="chart-subtitle">Weekly buckets · kg CO₂e · annualized estimates excluded</p>
                <div className="chart-wrap" role="img" aria-label="Weekly activity emission trend chart with an accessible data table below">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={trends} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                      <CartesianGrid stroke="var(--line)" strokeDasharray="3 5" vertical={false} />
                      <XAxis dataKey="period_start" tickFormatter={(value: string) => value.slice(5)} tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} width={48} />
                      <Tooltip formatter={(value) => [`${formatKg(Number(value))} kg CO₂e`, 'Logged activity']} labelFormatter={(value) => `Week of ${formatDate(String(value))}`} />
                      <Bar dataKey="total_kg_co2e" fill="#27805b" radius={[5, 5, 0, 0]} maxBarSize={34} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <DataTable headers={['Week starting', 'Logged emissions', 'Records']} rows={trends.map((item) => [formatDate(item.period_start), `${formatKg(item.total_kg_co2e)} kg CO₂e`, String(item.activity_count)])} />
              </Card>
              <Card className="chart-card category-card">
                <div className="card-heading"><div><p className="eyebrow">Trailing history</p><h2>By category</h2></div></div>
                <p className="chart-subtitle">Range: {formatDate(history?.start_date ?? '')} — {formatDate(history?.end_date ?? '')}</p>
                {categories.length ? <>
                  <div className="donut-wrap" role="img" aria-label="Category share of logged activity emissions; table follows">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie data={categories} dataKey="total_kg_co2e" nameKey="category" innerRadius="60%" outerRadius="84%" paddingAngle={3}>
                          {categories.map((entry, index) => <Cell key={entry.category} fill={chartColors[index % chartColors.length]} />)}
                        </Pie>
                        <Tooltip formatter={(value) => [`${formatKg(Number(value))} kg CO₂e`, 'Logged activity']} />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="donut-center"><span>{history?.activity_count}</span><small>records</small></div>
                  </div>
                  <ul className="category-legend">{categories.map((item, index) => <li key={item.category}><span className="legend-swatch" style={{ backgroundColor: chartColors[index % chartColors.length] }} /><span>{displayCategory(item.category)}</span><strong>{formatKg(item.total_kg_co2e)} <small>kg</small></strong></li>)}</ul>
                  <DataTable headers={['Category', 'Emissions', 'Records']} rows={categories.map((item) => [displayCategory(item.category), `${formatKg(item.total_kg_co2e)} kg CO₂e`, String(item.activity_count)])} />
                </> : <EmptyState title="No category data in this range" message="A category chart will appear when dated activity records are available." />}
              </Card>
            </div>
          )}

          <div className="quick-links">
            <Link to="/app/calculator" className="quick-link-card"><span className="quick-link-icon"><CalendarDays size={18} /></span><span><strong>Annual footprint calculator</strong><small>Preview and save a separate annualized estimate.</small></span><ArrowRight size={17} /></Link>
            <Link to="/app/recommendations" className="quick-link-card"><span className="quick-link-icon"><ShieldCheck size={18} /></span><span><strong>Personal recommendations</strong><small>Review guidance ranked from your dated records.</small></span><ArrowRight size={17} /></Link>
          </div>
        </motion.div>
      )}
    </>
  )
}

function DataTable({ headers, rows }: { headers: string[]; rows: string[][] }) {
  return <div className="accessible-data-table"><table><caption className="sr-only">Chart data table</caption><thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={`${row[0]}-${index}`}>{row.map((cell, cellIndex) => <td key={`${cellIndex}-${cell}`}>{cell}</td>)}</tr>)}</tbody></table></div>
}
