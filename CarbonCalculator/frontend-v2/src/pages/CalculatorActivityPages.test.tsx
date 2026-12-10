import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { CalculationResult, EmissionFactor, FactorCatalog } from '../api/types'
import { CalculatorPage } from './CalculatorActivityPages'

const flightFactors: EmissionFactor[] = [
  {
    factor_id: 'flight-direct',
    category: 'flight',
    activity_type: 'international_non_uk_economy',
    factor_value: 0.06449,
    activity_unit: 'passenger_km',
    factor_unit: 'kg CO2e/passenger_km',
    geography: 'GB',
    proxy_for: ['IN'],
    emissions_basis: 'co2e',
    gas_coverage: 'Direct CO2, CH4 and N2O',
    boundary: 'International non-UK route.',
    methodology: 'Source methodology.',
    factor_version: 'test-v1',
    aviation_effects: 'direct_only',
    source: { publisher: 'Test source', publication_year: 2026 },
  },
  {
    factor_id: 'flight-rf',
    category: 'flight',
    activity_type: 'international_non_uk_economy',
    factor_value: 0.10916,
    activity_unit: 'passenger_km',
    factor_unit: 'kg CO2e/passenger_km',
    geography: 'GB',
    proxy_for: ['IN'],
    emissions_basis: 'co2e_with_aviation_rf',
    gas_coverage: 'Direct emissions plus radiative-forcing uplift',
    boundary: 'International non-UK route.',
    methodology: 'Source methodology.',
    factor_version: 'test-v1',
    aviation_effects: 'with_radiative_forcing',
    source: { publisher: 'Test source', publication_year: 2026 },
  },
]

const catalog: FactorCatalog = {
  dataset_version: 'test-v1',
  last_source_reviewed: '2026-01-01',
  factors: [
    ...flightFactors,
    {
      factor_id: 'grid-electricity',
      category: 'electricity',
      activity_type: 'grid_electricity',
      factor_value: 0.65,
      activity_unit: 'kWh',
      factor_unit: 'kg CO2e/kWh',
      geography: 'GB',
      proxy_for: ['IN'],
      emissions_basis: 'co2e',
      gas_coverage: 'CO2, CH4 and N2O',
      boundary: 'Grid electricity activity.',
      methodology: 'Source methodology.',
      factor_version: 'test-v1',
      source: { publisher: 'Test source', publication_year: 2026 },
    },
    {
      factor_id: 'bus',
      category: 'transport',
      activity_type: 'average_local_bus',
      factor_value: 1,
      activity_unit: 'passenger_km',
      factor_unit: 'kg CO2e/passenger_km',
      geography: 'GB',
      proxy_for: [],
      emissions_basis: 'co2e',
      gas_coverage: 'CO2, CH4 and N2O',
      boundary: 'Bus activity.',
      methodology: 'Source methodology.',
      factor_version: 'test-v1',
      source: { publisher: 'Test source', publication_year: 2026 },
    },
  ],
  unavailable_factors: [],
}

const previewResult: CalculationResult = {
  mode: 'annualized_estimate',
  target_country: 'IN',
  unit: 'kg CO2e',
  period: 'year',
  basis: 'annualized_estimate',
  is_estimate: true,
  total_kg_co2e: 10,
  category_totals_kg_co2e: { flight: 10 },
  activities: [],
  proxy_notice: null,
  coverage_notice: null,
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('flight factor selection', () => {
  it('sends the factor matching the selected aviation-effects option', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'factors').mockResolvedValue(catalog)
    vi.spyOn(api, 'estimates').mockResolvedValue({
      success: true,
      estimates: [],
      pagination: { page: 1, per_page: 10, total: 0, pages: 0 },
      included_in_activity_totals: false,
    })
    const preview = vi.spyOn(api, 'preview').mockResolvedValue({
      success: true,
      result: previewResult,
    })

    render(<MemoryRouter><CalculatorPage /></MemoryRouter>)

    await screen.findByLabelText('Activity category')
    expect(screen.getByRole('combobox', { name: /Target country/ })).toHaveValue('IN')
    await user.selectOptions(screen.getByLabelText('Activity category'), 'flight')
    await user.selectOptions(screen.getByLabelText('Aviation effects'), 'with_radiative_forcing')
    await user.click(screen.getByLabelText(/Allow international proxy factors/))
    await user.type(screen.getByLabelText(/Quantity \(passenger-kilometres\)/), '400')
    await user.click(screen.getByRole('button', { name: 'Calculate preview' }))

    await waitFor(() => expect(preview).toHaveBeenCalledOnce())
    const request = preview.mock.calls.at(-1)?.[0]
    expect(request?.activities[0]).toMatchObject({
      factor_id: 'flight-rf',
      aviation_effects: 'with_radiative_forcing',
      origin_country: 'IN',
      destination_country: 'SG',
    })
  })

  it('blocks unsupported GB routes before submitting a preview', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'factors').mockResolvedValue(catalog)
    vi.spyOn(api, 'estimates').mockResolvedValue({
      success: true,
      estimates: [],
      pagination: { page: 1, per_page: 10, total: 0, pages: 0 },
      included_in_activity_totals: false,
    })
    const preview = vi.spyOn(api, 'preview')

    render(<MemoryRouter><CalculatorPage /></MemoryRouter>)

    await screen.findByLabelText('Activity category')
    await user.selectOptions(screen.getByLabelText('Activity category'), 'flight')
    await user.clear(screen.getByLabelText('Origin country'))
    await user.type(screen.getByLabelText('Origin country'), 'GB')
    await user.click(screen.getByLabelText(/Allow international proxy factors/))
    await user.type(screen.getByLabelText(/Quantity \(passenger-kilometres\)/), '400')
    await user.click(screen.getByRole('button', { name: 'Calculate preview' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('does not cover routes to or from GB')
    expect(preview).not.toHaveBeenCalled()
  })

  it('submits multiple activities together in one annualized estimate', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'factors').mockResolvedValue(catalog)
    vi.spyOn(api, 'estimates').mockResolvedValue({
      success: true,
      estimates: [],
      pagination: { page: 1, per_page: 10, total: 0, pages: 0 },
      included_in_activity_totals: false,
    })
    const preview = vi.spyOn(api, 'preview').mockResolvedValue({
      success: true,
      result: previewResult,
    })

    render(<MemoryRouter><CalculatorPage /></MemoryRouter>)

    await screen.findByLabelText('Activity category')
    await user.click(screen.getByLabelText(/Allow international proxy factors/))
    await user.type(screen.getByLabelText(/Quantity \(passenger-kilometres\)/), '300')
    await user.click(screen.getByRole('button', { name: 'Add another activity' }))
    const categories = screen.getAllByLabelText('Activity category')
    await user.selectOptions(categories[1]!, 'electricity')
    await user.type(screen.getByLabelText(/Quantity \(kWh\)/), '150')
    await user.click(screen.getByRole('button', { name: 'Calculate preview' }))

    await waitFor(() => expect(preview).toHaveBeenCalledOnce())
    const request = preview.mock.calls.at(-1)?.[0]
    expect(request?.activities).toHaveLength(2)
    expect(request?.activities.map((activity) => activity.category)).toEqual([
      'transport',
      'electricity',
    ])
  })
})
