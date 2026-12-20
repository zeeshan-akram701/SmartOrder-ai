import type { Draft, DraftItem, DraftUpdate, Product } from '../../types/api'

// The editor keeps its own copy of each line while the user types.
// Numbers stay as strings until saving so half-typed values like "1." work.
export interface EditableItem {
  key: string
  id: string | null
  product: Product | null
  quantity: string
  unit: string
  rate: string
  note: string
  server: DraftItem | null // what the backend last said about this line
}

let counter = 0
export const newKey = () => `new-${++counter}`

export function toEditable(item: DraftItem): EditableItem {
  return {
    key: item.id,
    id: item.id,
    product: item.product,
    quantity: item.quantity_original === null ? '' : String(item.quantity_original),
    unit: item.unit_original ?? '',
    rate: item.rate === null ? '' : String(item.rate),
    note: item.note ?? '',
    server: item,
  }
}

export function blankItem(): EditableItem {
  return { key: newKey(), id: null, product: null, quantity: '1', unit: '', rate: '', note: '', server: null }
}

function num(value: string): number | null {
  const v = value.trim()
  if (!v) return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

export function toUpdate(draft: Draft, items: EditableItem[], customer: string, note: string): DraftUpdate {
  return {
    version: draft.version,
    customer_name: customer.trim() || null,
    note: note.trim() || null,
    items: items.map((i) => ({
      id: i.id,
      product_id: i.product?.id ?? null,
      quantity_original: num(i.quantity),
      unit_original: i.unit || null,
      rate: num(i.rate),
      note: i.note.trim() || null,
    })),
  }
}

/** Problems we can spot instantly in the browser, before saving. */
export function localProblems(item: EditableItem): string[] {
  const out: string[] = []
  if (!item.product) out.push('Choose a product')
  const q = num(item.quantity)
  if (q === null) out.push('Enter a quantity')
  else if (q <= 0) out.push('Quantity must be more than 0')
  if (!item.unit) out.push('Choose a unit')
  return out
}

export function isDirty(item: EditableItem): boolean {
  const s = item.server
  if (!s) return true
  return (
    (item.product?.id ?? null) !== s.product_id ||
    num(item.quantity) !== s.quantity_original ||
    (item.unit || null) !== s.unit_original ||
    num(item.rate) !== s.rate ||
    (item.note.trim() || null) !== s.note
  )
}
