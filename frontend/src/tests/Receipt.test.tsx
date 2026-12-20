import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Receipt } from '../features/receipt/Receipt'
import type { Draft } from '../types/api'

const draft: Draft = {
  id: 'd1', request_id: 'r1', order_number: 'SO-261220-ABC123', version: 2, status: 'confirmed',
  customer_name: 'Bismillah Store', note: null, source_text: '2 ture cheeni', input_type: 'text', ignored_phrases: [],
  can_confirm: false, blocking_issue_count: 0, total_amount: 14000,
  created_at: '2026-12-20T10:00:00Z', updated_at: '2026-12-20T10:00:00Z', confirmed_at: '2026-12-20T10:05:00Z',
  integration: { target: 'maalhub', status: 'not_configured', message: null },
  items: [{
    id: 'i1', position: 0, source: 'ai', raw_phrase: '2 ture cheeni', product_phrase: 'cheeni',
    product_id: 'p1', product: { id: 'p1', sku: 'SUG-001', name: 'Sugar', name_urdu: 'چینی', category: 'sugar', default_unit: 'kg' },
    match_status: 'matched', confidence: 100, candidates: [], quantity_original: 2, unit_original: 'tura',
    unit_raw: 'ture', quantity_normalized: 100, unit_normalized: 'kg', rate: 7000, amount: 14000, note: null, warnings: [],
  }],
}

describe('Receipt', () => {
  it('shows order number, product, both quantities and total', () => {
    render(<Receipt draft={draft} units={[{ code: 'tura', label: 'tura', label_ur: 'تورا' }]} />)
    expect(screen.getByText('SO-261220-ABC123')).toBeInTheDocument()
    expect(screen.getByText('Sugar')).toBeInTheDocument()
    expect(screen.getByText('چینی')).toBeInTheDocument()
    expect(screen.getByText('= 100 kg')).toBeInTheDocument()
    expect(screen.getByText('100 kg')).toBeInTheDocument() // total weight
    expect(screen.getAllByText('Rs 14,000').length).toBeGreaterThan(0)
  })
})
