import { describe, expect, it } from 'vitest'
import { blankItem, isDirty, localProblems } from '../features/order-confirmation/editable'

describe('editable lines', () => {
  it('flags a new line without product or unit', () => {
    const item = blankItem()
    expect(localProblems(item)).toEqual(['Choose a product', 'Choose a unit'])
    expect(isDirty(item)).toBe(true)
  })

  it('rejects zero quantity', () => {
    const item = { ...blankItem(), quantity: '0', unit: 'kg' }
    expect(localProblems(item)).toContain('Quantity must be more than 0')
  })
})
