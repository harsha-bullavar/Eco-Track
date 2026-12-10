export interface ApiErrorPayload {
  success?: boolean
  code?: string
  message?: string
}

export interface User {
  id: number
  name: string
  email: string
  created_at: string
}

export interface AuthStatus {
  authenticated: boolean
  user: User | null
}

export interface FactorSource {
  url?: string | null
  download_url?: string | null
  publisher?: string | null
  publication_year?: number | null
  document?: string | null
  sheet?: string | null
  location?: string | null
}

export interface EmissionFactor {
  factor_id: string
  category: string
  activity_type: string
  factor_value: number
  activity_unit: string
  factor_unit: string
  geography: string
  proxy_for: string[]
  emissions_basis: string
  gas_coverage: string
  boundary: string
  methodology: string
  factor_version: string
  aviation_effects?: 'direct_only' | 'with_radiative_forcing'
  components?: Record<string, number>
  source: FactorSource
  unavailable_reason?: string
}

export interface FactorCatalog {
  dataset_version: string
  last_source_reviewed: string
  factors: EmissionFactor[]
  unavailable_factors: Array<{
    category: string
    geography: string
    reason: string
  }>
}

export interface CalculationActivity {
  entry_id: string
  category: string
  activity_type: string
  amount: string
  unit: string
  factor_id?: string
  frequency?: 'day' | 'week' | 'month' | 'year'
  activity_date?: string
  occupants?: number
  origin_country?: string
  destination_country?: string
  aviation_effects?: 'direct_only' | 'with_radiative_forcing'
}

export interface CalculationRequest {
  mode: 'activity' | 'annualized_estimate'
  target_country: string
  allow_international_proxy: boolean
  activities: CalculationActivity[]
}

export interface CalculationResult {
  mode: string
  target_country: string
  unit: 'kg CO2e'
  period: string
  basis: 'dated_activity' | 'annualized_estimate'
  is_estimate: boolean
  total_kg_co2e: number
  category_totals_kg_co2e: Record<string, number>
  activities: Array<{
    category: string
    activity_type: string
    amount: string
    unit: string
    emissions_kg_co2e: number
    factor: Record<string, unknown> | null
    is_international_proxy: boolean
  }>
  proxy_notice: string | null
  coverage_notice: string | null
}

export interface ActivityRecord {
  id: number
  category: string
  activity_type: string
  input_quantity: string
  input_unit: string
  activity_date: string
  emissions_kg_co2e: number
  unit: string
  gas_coverage: string
  calculation_boundary: string
  emissions_basis: string
  emission_factor: {
    factor_id: string
    value: string
    unit: string
    version: string
    geographic_applicability: string
  } | null
  target_country: string
  is_international_proxy: boolean
  source_provenance: Record<string, unknown>
  calculation_provenance: {
    request?: CalculationRequest
    result?: Record<string, unknown>
    [key: string]: unknown
  }
  created_at: string
  updated_at: string
}

export interface EstimateRecord {
  id: number
  target_country: string
  basis: 'annualized_estimate'
  total_kg_co2e_per_year: number
  unit: 'kg CO2e/year'
  category_totals_kg_co2e_per_year: Record<string, number>
  proxy_used: boolean
  coverage_notice: string | null
  coverage: Record<string, unknown>
  calculation_provenance: Record<string, unknown>
  created_at: string
}

export interface Pagination {
  page: number
  per_page: number
  total: number
  pages: number
}

export interface ActivityListResponse {
  success: true
  activities: ActivityRecord[]
  pagination: Pagination
  timezone: string
}

export interface EstimateListResponse {
  success: true
  estimates: EstimateRecord[]
  pagination: Pagination
  included_in_activity_totals: false
}

export interface AnalyticsResponse {
  success: true
  timezone: string
  as_of_date: string
  logged_activity_totals: Record<
    'daily' | 'weekly' | 'monthly' | 'yearly',
    { start_date: string; end_date: string; total_kg_co2e: number; activity_count: number }
  >
  history: {
    start_date: string
    end_date: string
    granularity: string
    category_totals: Array<{ category: string; total_kg_co2e: number; activity_count: number }>
    trends: Array<{ period_start: string; total_kg_co2e: number; activity_count: number }>
    activity_count: number
    proxy_activity_count: number
    incomplete_gas_coverage_activity_count: number
  }
  annual_estimates: {
    count: number
    latest: EstimateRecord | null
    included_in_logged_activity_totals: false
  }
  coverage: Record<string, unknown>
}

export interface ReductionEstimate {
  status: 'projected' | 'unavailable'
  amount_kg_co2e: number | null
  unit: string
  basis: string | null
  reason: string
  assumptions: string[]
  source_metadata: Array<Record<string, unknown>>
  proxy_used: boolean
}

export interface Recommendation {
  title: string
  description: string
  category: string
  priority: 'high' | 'medium' | 'low'
  priority_rank: number
  reasoning: string
  suggested_action: string
  estimated_reduction: ReductionEstimate
  actual_achieved_reduction: { status: string; amount_kg_co2e: number | null; reason: string }
  disclosures: string[]
  source_metadata: Array<Record<string, unknown>>
  data: {
    activity_count: number
    emissions_kg_co2e: number
    share_of_logged_emissions_percent: number | null
    proxy_activity_count: number
    incomplete_gas_coverage_activity_count: number
  }
}

export interface RecommendationResponse {
  success: true
  basis: 'dated_activity'
  annualized_estimates_included: false
  ranking_method: string
  recommendations: Recommendation[]
  coverage: {
    recorded_categories: string[]
    unrecorded_categories: string[]
    unrecorded_categories_are_zero: false
    by_target_country: Record<string, unknown>
    notice: string
  }
}

export interface ChatResponse {
  success: true
  assistant_type: 'rule_based'
  intent: string
  reply: string
  data_summary: Record<string, unknown> | null
  suggested_follow_ups: string[]
  source_metadata: Array<Record<string, unknown>>
  requires_authentication: boolean
  timestamp: string
}
