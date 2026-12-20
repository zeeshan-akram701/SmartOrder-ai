import type { Draft, DraftItem, Unit } from '../types/api'

export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return '—'
  return Number.isInteger(n) ? n.toLocaleString('en-PK') : n.toLocaleString('en-PK', { maximumFractionDigits: 3 })
}

export function formatMoney(n: number | null | undefined): string {
  if (n === null || n === undefined) return ''
  return 'Rs ' + n.toLocaleString('en-PK', { maximumFractionDigits: 2 })
}

export function unitLabel(code: string | null, units: Unit[] = []): string {
  if (!code) return ''
  return units.find((u) => u.code === code)?.label ?? code
}

/** "2 tura" plus "= 100 kg" when a conversion rule applied. */
export function quantityText(item: Pick<DraftItem, 'quantity_original' | 'unit_original'>, units: Unit[] = []): string {
  if (item.quantity_original === null) return '—'
  return `${formatNumber(item.quantity_original)} ${unitLabel(item.unit_original, units)}`.trim()
}

export function normalizedText(
  item: Pick<DraftItem, 'quantity_original' | 'unit_original' | 'quantity_normalized' | 'unit_normalized'>,
): string | null {
  if (item.quantity_normalized === null || !item.unit_normalized) return null
  if (item.unit_normalized === item.unit_original) return null
  return `= ${formatNumber(item.quantity_normalized)} ${item.unit_normalized}`
}

/** Sum of every line that ends up in kg (handy on a kiryana receipt). */
export function totalKg(draft: Pick<Draft, 'items'>): number | null {
  let sum = 0
  let any = false
  for (const i of draft.items) {
    if (i.unit_normalized === 'kg' && i.quantity_normalized !== null) {
      sum += i.quantity_normalized
      any = true
    }
  }
  return any ? Math.round(sum * 1000) / 1000 : null
}

export function formatDateTime(iso: string | null): string {
  if (!iso) return ''
  return new Date(iso).toLocaleString('en-PK', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
