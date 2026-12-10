import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { AnalyticsResponse, AuthStatus } from '../api/types'
import { AuthProvider } from '../auth/AuthProvider'
import { DashboardPage } from './DashboardPage'
import { AnalyticsPage } from './HistoryAnalyticsPages'

const emptyAnalytics: AnalyticsResponse = {
  success: true,
  timezone: 'Asia/Kolkata',
  as_of_date: '2026-12-09',
  logged_activity_totals: {
    daily: { start_date: '2026-12-09', end_date: '2026-12-09', total_kg_co2e: 0, activity_count: 0 },
    weekly: { start_date: '2026-12-07', end_date: '2026-12-09', total_kg_co2e: 0, activity_count: 0 },
    monthly: { start_date: '2026-12-01', end_date: '2026-12-09', total_kg_co2e: 0, activity_count: 0 },
    yearly: { start_date: '2026-01-01', end_date: '2026-12-09', total_kg_co2e: 0, activity_count: 0 },
  },
  history: {
    start_date: '2025-12-10',
    end_date: '2026-12-09',
    granularity: 'week',
    category_totals: [],
    trends: [],
    activity_count: 0,
    proxy_activity_count: 0,
    incomplete_gas_coverage_activity_count: 0,
  },
  annual_estimates: { count: 0, latest: null, included_in_logged_activity_totals: false },
  coverage: { target_country: 'IN', unavailable_categories: [], proxy_categories: [], by_target_country: {} },
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('dashboard empty state', () => {
  it('does not present absent activity or annual estimates as user statistics', async () => {
    vi.spyOn(api, 'authStatus').mockResolvedValue({
      authenticated: true,
      user: { id: 1, name: 'Test User', email: 'test@example.invalid', created_at: '2026-01-01T00:00:00Z' },
    } satisfies AuthStatus)
    vi.spyOn(api, 'analytics').mockResolvedValue(emptyAnalytics)

    render(<MemoryRouter><AuthProvider><DashboardPage /></AuthProvider></MemoryRouter>)

    expect(await screen.findByText('Your activity timeline is ready')).toBeInTheDocument()
    expect(screen.getByText('No saved annualized estimate yet.')).toBeInTheDocument()
    expect(screen.getByText(/Unrecorded categories and unavailable factor coverage are unknown, not zero/)).toBeInTheDocument()
    await waitFor(() => expect(api.analytics).toHaveBeenCalledWith('week'))
  })
})

describe('analytics summary order', () => {
  it('presents daily, weekly, monthly, and yearly cards in order', async () => {
    vi.spyOn(api, 'analytics').mockResolvedValue(emptyAnalytics)
    const { container } = render(<MemoryRouter><AnalyticsPage /></MemoryRouter>)

    expect(await screen.findByText('Daily logged')).toBeInTheDocument()
    const labels = [...container.querySelectorAll('.summary-strip .summary-tile > p')]
      .slice(0, 4)
      .map((element) => element.textContent)
    expect(labels).toEqual(['Daily logged', 'Weekly logged', 'Monthly logged', 'Yearly logged'])
  })
})
