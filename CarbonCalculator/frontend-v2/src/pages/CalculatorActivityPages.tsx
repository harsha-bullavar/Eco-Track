import { AlertCircle, CheckCircle2, ChevronLeft, ChevronRight, Info, Plus, Save, ShieldCheck, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { api, ApiError } from '../api/client'
import { useResource } from '../api/useResource'
import { displayCategory, formatDate, formatFactorUnit, formatKg, formatUnit, humanize, todayInIndia } from '../api/format'
import type {
  CalculationActivity,
  CalculationRequest,
  CalculationResult,
  EmissionFactor,
  EstimateRecord,
  FactorCatalog,
} from '../api/types'
import { Card, ErrorState, LoadingState, PageHeader } from '../components/States'
import { Disclosure } from '../components/Disclosure'

interface ActivityDraft {
  category: string
  activityType: string
  amount: string
  factorId: string
  targetCountry: string
  allowProxy: boolean
  activityDate: string
  frequency: 'day' | 'week' | 'month' | 'year'
  occupants: string
  originCountry: string
  destinationCountry: string
  aviationEffects: 'direct_only' | 'with_radiative_forcing'
}

interface DraftEntry {
  id: string
  draft: ActivityDraft
}

const initialDraft = (mode: 'activity' | 'estimate'): ActivityDraft => ({
  category: 'transport',
  activityType: 'average_local_bus',
  amount: '',
  factorId: '',
  targetCountry: 'IN',
  allowProxy: false,
  activityDate: todayInIndia(),
  frequency: mode === 'estimate' ? 'month' : 'day',
  occupants: '1',
  originCountry: 'IN',
  destinationCountry: 'SG',
  aviationEffects: 'direct_only',
})

export function CalculatorPage() {
  const [entries, setEntries] = useState<DraftEntry[]>(() => [
    { id: crypto.randomUUID(), draft: initialDraft('estimate') },
  ])
  const [preview, setPreview] = useState<CalculationResult | null>(null)
  const [estimate, setEstimate] = useState<EstimateRecord | null>(null)
  const [loadingPreview, setLoadingPreview] = useState(false)
  const [loadingSave, setLoadingSave] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [estimatePage, setEstimatePage] = useState(1)
  const factors = useResource<FactorCatalog>('factor-catalog', api.factors)
  const estimateHistory = useResource(`estimates-${estimatePage}`, () => api.estimates(estimatePage, 10))
  const request = useMemo(
    () => buildRequest(entries.map((entry) => entry.draft), 'annualized_estimate'),
    [entries],
  )
  const sharedDraft = entries[0]?.draft ?? initialDraft('estimate')

  function invalidatePreview() {
    setPreview(null)
    setEstimate(null)
    setError(null)
    setNotice(null)
  }

  function updateEntry(id: string, update: (current: ActivityDraft) => ActivityDraft) {
    setEntries((current) => current.map((entry) =>
      entry.id === id ? { ...entry, draft: update(entry.draft) } : entry,
    ))
    invalidatePreview()
  }

  function updateSharedDraft(partial: Partial<Pick<ActivityDraft, 'targetCountry' | 'allowProxy'>>) {
    setEntries((current) => current.map((entry) => ({
      ...entry,
      draft: { ...entry.draft, ...partial, factorId: '' },
    })))
    invalidatePreview()
  }

  function addActivity() {
    setEntries((current) => {
      const source = current[0]?.draft ?? initialDraft('estimate')
      return [...current, {
        id: crypto.randomUUID(),
        draft: {
          ...initialDraft('estimate'),
          targetCountry: source.targetCountry,
          allowProxy: source.allowProxy,
        },
      }]
    })
    invalidatePreview()
  }

  function removeActivity(id: string) {
    setEntries((current) => current.length > 1
      ? current.filter((entry) => entry.id !== id)
      : current)
    invalidatePreview()
  }

  async function calculate(event: FormEvent) {
    event.preventDefault()
    const flightError = entries.map((entry) => validateFlight(entry.draft)).find(Boolean)
    if (flightError) {
      setError(flightError)
      return
    }
    setLoadingPreview(true)
    setError(null)
    setNotice(null)
    setEstimate(null)
    try {
      const response = await api.preview(request)
      setPreview(response.result)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The estimate preview could not be calculated.')
      setPreview(null)
    } finally { setLoadingPreview(false) }
  }

  async function saveEstimate() {
    if (!preview) return
    setLoadingSave(true)
    setError(null)
    try {
      const response = await api.createEstimate(request)
      setEstimate(response.estimate)
      setNotice('Annualized estimate saved separately from dated activity.')
      setEstimatePage(1)
      estimateHistory.reload()
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The annualized estimate could not be saved.')
    } finally { setLoadingSave(false) }
  }

  return <>
    <PageHeader eyebrow="Annual footprint" title="Annualized calculator" description="Preview an estimate using backend-verified factors, then choose whether to save it. This calculation is not a dated activity record." />
    <div className="calculator-layout">
      <Card>
        <form className="form-stack" onSubmit={(event) => void calculate(event)}>
          <div className="form-grid">
            <label className="field"><span>Target country</span><select value={sharedDraft.targetCountry} onChange={(event) => updateSharedDraft({ targetCountry: event.target.value })}>{countryOptions(factors.data).map((code) => <option key={code} value={code}>{countryName(code)} ({code})</option>)}</select><small>India is selected by default.</small></label>
          </div>
          <label className="proxy-consent"><input type="checkbox" checked={sharedDraft.allowProxy} onChange={(event) => updateSharedDraft({ allowProxy: event.target.checked })} /><span><strong>Allow international proxy factors</strong><small>Use only when the catalog permits it. The source country may differ from local conditions.</small></span></label>
          <div className="calculator-activities">
            {entries.map((entry, index) => <section className="calculator-activity" key={entry.id} aria-labelledby={`estimate-activity-${entry.id}`}>
              <div className="card-heading"><div><p className="eyebrow">Activity {index + 1}</p><h2 id={`estimate-activity-${entry.id}`}>Include in this estimate</h2></div>
                {entries.length > 1 && <button className="button-icon danger-icon" type="button" aria-label={`Remove activity ${index + 1}`} onClick={() => removeActivity(entry.id)}><Trash2 size={16} /></button>}
              </div>
              <FactorBackedFields draft={entry.draft} setDraft={(update) => updateEntry(entry.id, update)} mode="estimate" catalog={factors.data} showGeographyControls={false} />
            </section>)}
          </div>
          <button className="button button-outline add-estimate-activity" type="button" onClick={addActivity}><Plus size={16} />Add another activity</button>
          {factors.loading && <LoadingState label="Loading verified emission factors" />}
          {factors.error && <ErrorState message={factors.error} onRetry={factors.reload} />}
          {error && <div className="form-alert" role="alert">{error}</div>}
          {notice && <div className="form-alert form-success" role="status"><CheckCircle2 size={17} />{notice}</div>}
          <div className="form-actions">          <button className="button button-primary" type="submit" disabled={loadingPreview || factors.loading || !factors.data}>{loadingPreview ? 'Calculating preview…' : 'Calculate preview'}</button>
            {preview && <button className="button button-outline" type="button" onClick={() => void saveEstimate()} disabled={loadingSave || !factors.data}>{loadingSave ? 'Saving…' : <><Save size={16} />Save estimate</>}</button>}
          </div>
        </form>
      </Card>
      <div className="calculator-aside">
        <Card className="calculation-result-card">
          <div className="result-icon"><ShieldCheck size={19} /></div>
          <p className="eyebrow">Preview only until saved</p>
          {preview ? <>
            <h2>{formatKg(preview.total_kg_co2e)} <span>kg CO₂e/year</span></h2>
            <p>Combined annualized estimate · {preview.activities.length} included activities</p>
            <div className="result-breakdown">{Object.entries(preview.category_totals_kg_co2e).map(([category, value]) => <div key={category}><span>{displayCategory(category)}</span><strong>{formatKg(value)} kg CO₂e/year</strong></div>)}</div>
            {preview.proxy_notice && <Disclosure tone="warning">{preview.proxy_notice}</Disclosure>}
            {preview.coverage_notice && <Disclosure tone="warning">{preview.coverage_notice}</Disclosure>}
          </> : <><h2 className="result-placeholder">Your estimate<br />will appear here</h2><p>No values are inferred before a successful backend calculation.</p></>}
          {estimate && <div className="saved-estimate"><CheckCircle2 size={17} /><span>Saved · {formatKg(estimate.total_kg_co2e_per_year)} kg CO₂e/year</span></div>}
        </Card>
        <Disclosure>Annualized estimates are stored separately and excluded from logged activity totals. A proxy factor is not a country-specific measurement.</Disclosure>
      </div>
    </div>
    <Card className="estimate-history-card">
      <div className="card-heading"><div><p className="eyebrow">Saved separately</p><h2>Annualized estimate history</h2></div><span className="pill">kg CO₂e/year</span></div>
      <p className="chart-subtitle">These estimates are not dated activity and are excluded from activity analytics.</p>
      {estimateHistory.loading && <LoadingState label="Loading saved estimates" />}
      {estimateHistory.error && <ErrorState message={estimateHistory.error} onRetry={estimateHistory.reload} />}
      {estimateHistory.data && estimateHistory.data.estimates.length === 0 && <p className="estimate-empty">No saved estimates yet. Calculate a preview and choose “Save estimate” to keep it.</p>}
      {estimateHistory.data && estimateHistory.data.estimates.length > 0 && <>
        <div className="table-scroll"><table><caption className="sr-only">Saved annualized estimates</caption><thead><tr><th>Saved</th><th>Total</th><th>Coverage</th><th>Category breakdown</th></tr></thead><tbody>
          {estimateHistory.data.estimates.map((record) => <tr key={record.id}><td>{formatDate(record.created_at)}</td><td><strong>{formatKg(record.total_kg_co2e_per_year)} kg CO₂e/year</strong></td><td>{record.proxy_used && <span className="pill pill-warning">Proxy used</span>}{record.coverage_notice && <small>{record.coverage_notice}</small>}{!record.proxy_used && !record.coverage_notice && 'See factor provenance'}</td><td>{Object.entries(record.category_totals_kg_co2e_per_year).map(([category, value]) => `${displayCategory(category)}: ${formatKg(value)}`).join(' · ')}</td></tr>)}
        </tbody></table></div>
        <div className="pagination"><span>{estimateHistory.data.pagination.total} estimate(s) · page {estimateHistory.data.pagination.page} of {Math.max(estimateHistory.data.pagination.pages, 1)}</span><div className="pagination-actions"><button className="button button-outline button-small" disabled={estimatePage <= 1} onClick={() => setEstimatePage((value) => Math.max(1, value - 1))}><ChevronLeft size={15} />Previous</button><button className="button button-outline button-small" disabled={estimatePage >= estimateHistory.data.pagination.pages} onClick={() => setEstimatePage((value) => value + 1)}>Next<ChevronRight size={15} /></button></div></div>
      </>}
    </Card>
  </>
}

export function ActivityPage() {
  const [draft, setDraft] = useState(() => initialDraft('activity'))
  const [created, setCreated] = useState<{ activity: import('../api/types').ActivityRecord; replay: boolean } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const retryKey = useRef<{ fingerprint: string; key: string } | null>(null)
  const factors = useResource<FactorCatalog>('factor-catalog', api.factors)
  const request = useMemo(() => buildRequest([draft], 'activity'), [draft])

  function updateDraft(update: (current: ActivityDraft) => ActivityDraft) {
    setDraft(update)
    setCreated(null)
    setError(null)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const flightError = validateFlight(draft)
    if (flightError) {
      setError(flightError)
      return
    }
    setLoading(true)
    setError(null)
    setCreated(null)
    const fingerprint = JSON.stringify(request)
    if (retryKey.current?.fingerprint !== fingerprint) {
      retryKey.current = { fingerprint, key: crypto.randomUUID() }
    }
    try {
      const result = await api.createActivity(request, retryKey.current.key)
      setCreated({ activity: result.activity, replay: result.idempotent_replay })
      retryKey.current = null
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The activity could not be saved. You can safely retry this same submission.')
    } finally { setLoading(false) }
  }

  return <>
    <PageHeader eyebrow="Dated activity" title="Log an activity" description="Record one supported activity for a specific date. Activity emissions are not annualized." />
    <Card className="activity-form-card">
      <form className="form-stack" onSubmit={(event) => void submit(event)}>
        <FactorBackedFields draft={draft} setDraft={updateDraft} mode="activity" catalog={factors.data} />
        {factors.loading && <LoadingState label="Loading verified emission factors" />}
        {factors.error && <ErrorState message={factors.error} onRetry={factors.reload} />}
        {error && <div className="form-alert" role="alert"><AlertCircle size={17} />{error}</div>}
        {created && <div className="form-alert form-success" role="status"><CheckCircle2 size={18} /><span>{created.replay ? 'This matching activity was already saved.' : 'Activity saved.'} {formatKg(created.activity.emissions_kg_co2e)} kg CO₂e on {created.activity.activity_date}.</span></div>}
        <div className="form-actions"><button className="button button-primary" type="submit" disabled={loading || factors.loading || !factors.data}>{loading ? 'Saving activity…' : 'Save dated activity'}</button></div>
      </form>
    </Card>
  </>
}

function FactorBackedFields({
  draft,
  setDraft,
  mode,
  catalog,
  showGeographyControls = true,
}: {
  draft: ActivityDraft
  setDraft: (update: (current: ActivityDraft) => ActivityDraft) => void
  mode: 'activity' | 'estimate'
  catalog: FactorCatalog | null
  showGeographyControls?: boolean
}) {
  const allFactors = catalog?.factors ?? []
  const categories = [...new Set(allFactors.map((factor) => factor.category))]
  const activityTypes = [...new Set(allFactors.filter((factor) => factor.category === draft.category).map((factor) => factor.activity_type))]
  const activityType = activityTypes.includes(draft.activityType) ? draft.activityType : activityTypes[0] ?? ''
  const matchingFactors = allFactors.filter((factor) =>
    factor.category === draft.category
      && factor.activity_type === activityType
      && (draft.category !== 'flight' || factor.aviation_effects === draft.aviationEffects),
  )
  const eligibleFactors = matchingFactors.filter((factor) =>
    factor.geography === draft.targetCountry || (draft.allowProxy && factor.proxy_for.includes(draft.targetCountry)),
  )
  const selectedFactor = eligibleFactors.find((factor) => factor.factor_id === draft.factorId) ?? eligibleFactors[0]
  const unitFactor = selectedFactor ?? matchingFactors[0]
  const changes = (partial: Partial<ActivityDraft>) => setDraft((current) => ({ ...current, ...partial }))

  useEffect(() => {
    if (activityType && activityType !== draft.activityType) {
      setDraft((current) => ({ ...current, activityType, factorId: '' }))
    }
  }, [activityType, draft.activityType, setDraft])
  useEffect(() => {
    if (selectedFactor && selectedFactor.factor_id !== draft.factorId) {
      setDraft((current) => ({ ...current, factorId: selectedFactor.factor_id }))
    }
  }, [selectedFactor, draft.factorId, setDraft])

  return <>
    <div className="form-grid">
      <label className="field"><span>Activity category</span><select value={draft.category} onChange={(event) => {
        const category = event.target.value
        const nextType = allFactors.find((factor) => factor.category === category)?.activity_type ?? ''
        changes({ category, activityType: nextType, factorId: '' })
      }}>{categories.map((category) => <option value={category} key={category}>{displayCategory(category)}</option>)}</select></label>
      <label className="field"><span>Activity type</span><select value={activityType} onChange={(event) => changes({ activityType: event.target.value, factorId: '' })}>{activityTypes.map((type) => <option value={type} key={type}>{humanize(type)}</option>)}</select></label>
      <label className="field"><span>Quantity {unitFactor ? `(${formatUnit(unitFactor.activity_unit)})` : ''}</span><input type="number" min="0" step="any" inputMode="decimal" value={draft.amount} onChange={(event) => changes({ amount: event.target.value })} required /></label>
      {showGeographyControls && <label className="field"><span>Target country</span><select value={draft.targetCountry} onChange={(event) => changes({ targetCountry: event.target.value, factorId: '' })}>{countryOptions(catalog).map((code) => <option key={code} value={code}>{countryName(code)} ({code})</option>)}</select></label>}
      {mode === 'activity'
        ? <label className="field"><span>Activity date</span><input type="date" value={draft.activityDate} max={todayInIndia()} onChange={(event) => changes({ activityDate: event.target.value })} required /></label>
        : <label className="field"><span>Reporting frequency</span><select value={draft.frequency} onChange={(event) => changes({ frequency: event.target.value as ActivityDraft['frequency'] })}><option value="day">Daily</option><option value="week">Weekly</option><option value="month">Monthly</option><option value="year">Yearly</option></select></label>}
      {activityType === 'average_petrol_car' && <label className="field"><span>Vehicle occupants</span><input type="number" min="1" max="100" step="1" value={draft.occupants} onChange={(event) => changes({ occupants: event.target.value })} required /><small>Used by the backend to allocate vehicle-kilometres.</small></label>}
      {draft.category === 'flight' && <>
        <label className="field"><span>Origin country</span><input value={draft.originCountry} maxLength={2} pattern="[A-Z]{2}" onChange={(event) => changes({ originCountry: event.target.value.toUpperCase() })} required /></label>
        <label className="field"><span>Destination country</span><input value={draft.destinationCountry} maxLength={2} pattern="[A-Z]{2}" onChange={(event) => changes({ destinationCountry: event.target.value.toUpperCase() })} required /></label>
        <label className="field"><span>Aviation effects</span><select value={draft.aviationEffects} onChange={(event) => changes({ aviationEffects: event.target.value as ActivityDraft['aviationEffects'] })}><option value="direct_only">Direct emissions only</option><option value="with_radiative_forcing">With radiative forcing</option></select></label>
      </>}
    </div>
    {showGeographyControls && <label className="proxy-consent"><input type="checkbox" checked={draft.allowProxy} onChange={(event) => changes({ allowProxy: event.target.checked, factorId: '' })} /><span><strong>Allow international proxy factors</strong><small>Use only when the catalog permits it. The source country may differ from local conditions.</small></span></label>}
    {matchingFactors.length > 0 && eligibleFactors.length === 0 && <Disclosure tone="warning">No locally applicable factor is available for this activity and target country. If the catalog lists an allowed proxy, opt in above to use it.</Disclosure>}
    {eligibleFactors.length > 0 && <label className="field"><span>Verified emission factor</span><select value={selectedFactor?.factor_id ?? ''} onChange={(event) => changes({ factorId: event.target.value })}>{eligibleFactors.map((factor) => <option key={factor.factor_id} value={factor.factor_id}>{factor.geography} source · {factor.factor_value} {formatFactorUnit(factor.factor_unit)}{factor.geography !== draft.targetCountry ? ' · proxy' : ''}</option>)}</select></label>}
    {selectedFactor && <FactorSummary factor={selectedFactor} targetCountry={draft.targetCountry} />}
    {draft.category === 'flight' && <p className="field-hint">The available flight proxy supports international routes only and excludes routes to or from GB. The selected factor must match the aviation-effects setting.</p>}
    {catalog?.unavailable_factors.length ? <details className="coverage-details"><summary><Info size={15} />Factor coverage limitations</summary><p>Unavailable factor categories are not treated as zero emissions.</p><ul>{catalog.unavailable_factors.map((item, index) => <li key={`${item.geography}-${item.category}-${index}`}><strong>{displayCategory(item.category)} · {item.geography}:</strong> {item.reason}</li>)}</ul></details> : null}
  </>
}

function FactorSummary({ factor, targetCountry }: { factor: EmissionFactor; targetCountry: string }) {
  return <div className="factor-summary">
    <div className="factor-summary-title"><ShieldCheck size={17} /><strong>{factor.source.publisher ?? 'Verified factor'}</strong><span>{factor.source.publication_year ?? factor.factor_version}</span></div>
    <p>{factor.boundary}</p>
    <div className="factor-summary-meta"><span>Gas coverage: {factor.gas_coverage}</span><span>Geography: {factor.geography}</span></div>
    {factor.geography !== targetCountry && <Disclosure tone="warning">Proxy factor from {countryName(factor.geography)} used for {countryName(targetCountry)}; local conditions may differ.</Disclosure>}
    {factor.emissions_basis === 'co2_only' && <Disclosure tone="warning">CO₂-only factor: this result does not cover all greenhouse gases and is not complete total CO₂e coverage.</Disclosure>}
    {factor.source.url && <a className="text-link" href={factor.source.url} target="_blank" rel="noreferrer">View source document ↗</a>}
  </div>
}

function buildRequest(drafts: ActivityDraft[], mode: 'activity' | 'annualized_estimate'): CalculationRequest {
  const firstDraft = drafts[0] ?? initialDraft(mode === 'activity' ? 'activity' : 'estimate')
  const activities = drafts.map((draft): CalculationActivity => {
    const activity: CalculationActivity = {
      entry_id: crypto.randomUUID(),
      category: draft.category,
      activity_type: draft.activityType,
      amount: draft.amount || '0',
      unit: getActivityUnit(draft),
    }
    if (Number(activity.amount) > 0 && draft.factorId) activity.factor_id = draft.factorId
    if (mode === 'activity') activity.activity_date = draft.activityDate
    else activity.frequency = draft.frequency
    if (draft.activityType === 'average_petrol_car') activity.occupants = Number(draft.occupants || 1)
    if (draft.category === 'flight') {
      activity.origin_country = draft.originCountry
      activity.destination_country = draft.destinationCountry
      activity.aviation_effects = draft.aviationEffects
    }
    return activity
  })
  return {
    mode,
    target_country: firstDraft.targetCountry,
    allow_international_proxy: firstDraft.allowProxy,
    activities,
  }
}

function countryOptions(catalog: FactorCatalog | null) {
  const countries = new Set(['IN'])
  for (const factor of catalog?.factors ?? []) {
    countries.add(factor.geography)
    factor.proxy_for.forEach((country) => countries.add(country))
  }
  for (const factor of catalog?.unavailable_factors ?? []) countries.add(factor.geography)
  return [...countries].sort((left, right) => {
    if (left === 'IN') return -1
    if (right === 'IN') return 1
    return countryName(left).localeCompare(countryName(right))
  })
}

function countryName(code: string) {
  return new Intl.DisplayNames(['en'], { type: 'region' }).of(code) ?? code
}

function validateFlight(draft: ActivityDraft) {
  if (draft.category !== 'flight') return null
  if (draft.originCountry === draft.destinationCountry) {
    return 'The available flight factor supports international routes only; origin and destination must differ.'
  }
  if (draft.originCountry === 'GB' || draft.destinationCountry === 'GB') {
    return 'The available flight proxy does not cover routes to or from GB.'
  }
  return null
}

function getActivityUnit(draft: ActivityDraft) {
  const units: Record<string, string> = {
    average_petrol_car: 'vehicle_km',
    average_local_bus: 'passenger_km',
    national_rail: 'passenger_km',
    grid_electricity: 'kWh',
    lpg_combustion: 'kg',
    natural_gas_combustion: 'm3',
    international_non_uk_economy: 'passenger_km',
    food_product_mass: 'kg',
    organic_food_waste: 'kg',
  }
  return units[draft.activityType] ?? ''
}
