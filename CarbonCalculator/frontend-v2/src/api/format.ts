export function humanize(value: string) {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function formatKg(value: number, fractionDigits = 2) {
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: fractionDigits }).format(value)
}

export function formatDate(value: string) {
  const isDateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value)
  const date = new Date(isDateOnly ? `${value}T12:00:00Z` : value)
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en-IN', {
      dateStyle: 'medium',
      timeZone: 'Asia/Kolkata',
    }).format(date)
}

export function formatUnit(unit: string) {
  const labels: Record<string, string> = {
    passenger_km: 'passenger-kilometres',
    vehicle_km: 'vehicle-kilometres',
    kWh: 'kWh',
    m3: 'm³',
    kg: 'kg',
  }
  return labels[unit] ?? humanize(unit)
}

export function formatFactorUnit(unit: string) {
  return unit
    .replaceAll('passenger_km', 'passenger-kilometre')
    .replaceAll('vehicle_km', 'vehicle-kilometre')
    .replaceAll('m3', 'm³')
    .replaceAll('CO2e', 'CO₂e')
}

export function todayInIndia() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date())
  const field = (type: string) => parts.find((part) => part.type === type)?.value ?? ''
  return `${field('year')}-${field('month')}-${field('day')}`
}

export function localDate(value: Date) {
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function displayCategory(category: string) {
  const labels: Record<string, string> = {
    electricity: 'Electricity',
    flight: 'Flights',
    food: 'Food',
    lpg: 'LPG',
    natural_gas: 'Natural gas',
    transport: 'Transport',
    waste: 'Waste',
  }
  return labels[category] ?? humanize(category)
}
