import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { RecommendationResponse } from '../api/types'
import { RecommendationsPage } from './InsightsPages'

const emptyRecommendations: RecommendationResponse = {
  success: true,
  basis: 'dated_activity',
  annualized_estimates_included: false,
  ranking_method: 'Highest compatible dated activity emissions first.',
  recommendations: [{
    title: 'Start recording supported activities',
    description: 'Log an activity to create a personal emissions baseline.',
    category: 'onboarding',
    priority: 'low',
    priority_rank: 1,
    reasoning: 'No dated activity records are available.',
    suggested_action: 'Log one supported activity.',
    estimated_reduction: {
      status: 'unavailable',
      amount_kg_co2e: null,
      unit: 'kg CO2e',
      basis: null,
      reason: 'No projected reduction can be calculated without activity data.',
      assumptions: [],
      source_metadata: [],
      proxy_used: false,
    },
    actual_achieved_reduction: {
      status: 'not_measured',
      amount_kg_co2e: null,
      reason: 'Achieved reductions are not measured.',
    },
    disclosures: [],
    source_metadata: [],
    data: {
      activity_count: 0,
      emissions_kg_co2e: 0,
      share_of_logged_emissions_percent: null,
      proxy_activity_count: 0,
      incomplete_gas_coverage_activity_count: 0,
    },
  }],
  coverage: {
    recorded_categories: [],
    unrecorded_categories: ['transport', 'electricity'],
    unrecorded_categories_are_zero: false,
    by_target_country: {},
    notice: 'Missing records are unknown, not zero.',
  },
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('recommendations onboarding state', () => {
  it('shows onboarding guidance and a link to log the first activity', async () => {
    vi.spyOn(api, 'recommendations').mockResolvedValue(emptyRecommendations)

    render(<MemoryRouter><RecommendationsPage /></MemoryRouter>)

    expect(await screen.findByText('There are no dated records yet. Start by logging an activity; recommendations will use recorded categories, not annualized estimates.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Log your first activity' })).toHaveAttribute('href', '/app/activities/new')
  })
})
