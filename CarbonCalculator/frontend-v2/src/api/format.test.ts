import { describe, expect, it } from 'vitest'
import { formatDate, formatFactorUnit, formatUnit } from './format'

describe('display formatting', () => {
  it('uses clear activity unit labels', () => {
    expect(formatUnit('passenger_km')).toBe('passenger-kilometres')
    expect(formatFactorUnit('kg CO2e/passenger_km')).toBe('kg CO₂e/passenger-kilometre')
  })

  it('formats calendar dates and timestamps in Indian time', () => {
    expect(formatDate('2026-12-09')).toContain('9 Dec 2026')
    expect(formatDate('2026-12-09T20:00:00.000Z')).toContain('10 Dec 2026')
  })
})
