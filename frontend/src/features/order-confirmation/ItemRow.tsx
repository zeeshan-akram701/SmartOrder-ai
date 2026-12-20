import { formatMoney, normalizedText } from '../../lib/format'
import type { Product, Unit } from '../../types/api'
import { isDirty, localProblems, type EditableItem } from './editable'
import { ProductPicker } from './ProductPicker'

interface Props {
  index: number
  item: EditableItem
  units: Unit[]
  catalogue: Product[]
  onChange: (next: EditableItem) => void
  onRemove: () => void
}

const STATUS_BADGE: Record<string, { text: string; cls: string }> = {
  matched: { text: 'AI matched', cls: 'bg-sky-50 text-sky-700' },
  ambiguous: { text: 'Needs your choice', cls: 'bg-amber-50 text-amber-700' },
  unmatched: { text: 'Not recognised', cls: 'bg-red-50 text-red-700' },
  user_selected: { text: 'You chose', cls: 'bg-brand-50 text-brand-700' },
}

export function ItemRow({ index, item, units, catalogue, onChange, onRemove }: Props) {
  const s = item.server
  const dirty = isDirty(item)
  const problems = localProblems(item)
  // Server warnings are only accurate for what was last saved.
  const serverWarnings = !dirty && s ? s.warnings : []
  const blocking = dirty ? problems : serverWarnings.filter((w) => w.blocking).map((w) => w.message)
  const hints = serverWarnings.filter((w) => !w.blocking)
  const badge = s ? STATUS_BADGE[s.match_status] : { text: 'Added by you', cls: 'bg-stone-100 text-stone-600' }
  const norm = s && !dirty ? normalizedText(s) : null
  const amount = Number(item.rate) && Number(item.quantity) ? Number(item.rate) * Number(item.quantity) : null

  function setProduct(p: Product) {
    onChange({ ...item, product: p, unit: item.unit || p.default_unit })
  }

  return (
    <li
      className={`rounded-xl border p-3 sm:p-4 ${
        blocking.length ? 'border-amber-300 bg-amber-50/30' : 'border-stone-200 bg-white'
      }`}
    >
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
        <span className="font-mono text-stone-400">#{index + 1}</span>
        <span className={`rounded-full px-2 py-0.5 font-medium ${badge.cls}`}>{badge.text}</span>
        {s?.raw_phrase && (
          <span className="text-stone-500">
            from <q dir="auto" className="font-medium text-stone-700">{s.raw_phrase}</q>
          </span>
        )}
        {dirty && s && <span className="text-stone-400">· edited</span>}
        <button
          type="button"
          onClick={onRemove}
          aria-label={`Remove line ${index + 1}`}
          className="ml-auto rounded-md px-2 py-1 text-stone-400 hover:bg-red-50 hover:text-red-600"
        >
          Remove
        </button>
      </div>

      <div className="grid gap-2 sm:grid-cols-[minmax(0,2.2fr)_90px_140px_110px]">
        <ProductPicker value={item.product} candidates={s?.candidates ?? []} catalogue={catalogue} onChange={setProduct} />
        <label className="block">
          <span className="sr-only">Quantity</span>
          <input
            inputMode="decimal"
            value={item.quantity}
            onChange={(e) => onChange({ ...item, quantity: e.target.value })}
            placeholder="Qty"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm outline-none focus:border-brand-600"
          />
        </label>
        <label className="block">
          <span className="sr-only">Unit</span>
          <select
            value={item.unit}
            onChange={(e) => onChange({ ...item, unit: e.target.value })}
            className="w-full rounded-lg border border-stone-300 bg-white px-2 py-2 text-sm outline-none focus:border-brand-600"
          >
            <option value="">Unit…</option>
            {units.map((u) => (
              <option key={u.code} value={u.code}>
                {u.label} · {u.label_ur}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          <span className="sr-only">Rate per unit (optional)</span>
          <input
            inputMode="decimal"
            value={item.rate}
            onChange={(e) => onChange({ ...item, rate: e.target.value })}
            placeholder="Rate (Rs)"
            className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm outline-none focus:border-brand-600"
          />
        </label>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
        <input
          dir="auto"
          value={item.note}
          onChange={(e) => onChange({ ...item, note: e.target.value })}
          placeholder="Note (optional), e.g. brand or size"
          className="min-w-0 flex-1 border-b border-transparent bg-transparent py-1 text-sm text-stone-600 outline-none placeholder:text-stone-400 hover:border-stone-200 focus:border-brand-600"
        />
        {norm && <span className="rounded-md bg-stone-100 px-2 py-0.5 text-xs font-medium text-stone-600">{norm}</span>}
        {amount ? <span className="text-sm font-medium text-stone-700">{formatMoney(amount)}</span> : null}
      </div>

      {(blocking.length > 0 || hints.length > 0) && (
        <ul className="mt-2 space-y-0.5 text-xs">
          {blocking.map((m) => (
            <li key={m} className="font-medium text-amber-800">⚠ {m}</li>
          ))}
          {hints.map((w) => (
            <li key={w.code} className="text-stone-500">ⓘ {w.message}</li>
          ))}
        </ul>
      )}
    </li>
  )
}
