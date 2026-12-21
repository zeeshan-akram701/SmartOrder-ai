import { describe, expect, it } from 'vitest'
import { normalizedText, quantityText, totalKg } from '../lib/format'
import { parseHash } from '../app/useHashRoute'

describe('format helpers', () => {
  it('shows the original quantity and the converted one', () => {
    const item = { quantity_original: 2, unit_original: 'tura', quantity_normalized: 100, unit_normalized: 'kg' }
    expect(quantityText(item)).toBe('2 tura')
    expect(normalizedText(item)).toBe('= 100 kg')
  })

  it('hides the conversion when the unit did not change', () => {
    expect(normalizedText({ quantity_original: 5, unit_original: 'kg', quantity_normalized: 5, unit_normalized: 'kg' })).toBeNull()
  })

  it('adds up kilograms', () => {
    const items = [
      { unit_normalized: 'kg', quantity_normalized: 100 },
      { unit_normalized: 'kg', quantity_normalized: 5.5 },
      { unit_normalized: 'piece', quantity_normalized: 12 },
    ]
    expect(totalKg({ items } as never)).toBe(105.5)
  })
})

describe('router', () => {
  it('reads pages from the hash', () => {
    expect(parseHash('#/')).toEqual({ name: 'home' })
    expect(parseHash('#/orders')).toEqual({ name: 'orders' })
    expect(parseHash('#/drafts/abc')).toEqual({ name: 'review', draftId: 'abc' })
    expect(parseHash('#/drafts/abc/receipt')).toEqual({ name: 'receipt', draftId: 'abc' })
  })
})
