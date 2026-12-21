import { Icon } from '../../components/Icon'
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

// Each match status has its own colour: a stripe on the left of the line and a small badge.
const STATUS_BADGE: Record<string, { text: string; cls: string; bar: string }> = {
  matched: { text: 'AI matched', cls: 'bg-sky-50 text-sky-700', bar: 'bg-sky-400' },
  ambiguous: { text: 'Needs your choice', cls: 'bg-amber-50 text-amber-700', bar: 'bg-amber-400' },
  unmatched: { text: 'Not recognised', cls: 'bg-rose-50 text-rose-700', bar: 'bg-rose-400' },
  user_selected: { text: 'You chose', cls: 'bg-brand-50 text-brand-700', bar: 'bg-brand-500' },
}
const ADDED = { text: 'Added by you', cls: 'bg-violet-50 text-violet-700', bar: 'bg-violet-400' }

export function ItemRow({ index, item, units, catalogue, onChange, onRemove }: Props) {
  const s = item.server
  const dirty = isDirty(item)
  const problems = localProblems(item)
  // Server warnings are only accurate for what was last saved.
  const serverWarnings = !dirty && s ? s.warnings : []
  const blocking = dirty ? problems : serverWarnings.filter((w) => w.blocking).map((w) => w.message)
  const hints = serverWarnings.filter((w) => !w.blocking)
  const badge = s ? (STATUS_BADGE[s.match_status] ?? STATUS_BADGE.matched) : ADDED
  const norm = s && !dirty ? normalizedText(s) : null
  const amount = Number(item.rate) && Number(item.quantity) ? Number(item.rate) * Number(item.quantity) : null

  function setProduct(p: Product) {
    onChange({ ...item, product: p, unit: item.unit || p.default_unit })
  }

  return (
    <li className={`relative px-4 py-3.5 ${blocking.length ? 'bg-amber-50/40' : ''}`}>
      <span className={`absolute inset-y-2 left-0 w-1 rounded-r-full ${badge.bar}`} aria-hidden />

      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-3 gap-y-2 md:grid-cols-[24px_minmax(0,1fr)_76px_128px_96px_92px_32px] md:items-center">
        <span className="hidden font-mono text-xs text-slate-400 md:block">{index + 1}</span>

        <div className="min-w-0">
          <ProductPicker value={item.product} candidates={s?.candidates ?? []} catalogue={catalogue} onChange={setProduct} />
        </div>

        <div className="col-span-2 grid grid-cols-[72px_minmax(0,1fr)_96px] gap-2 md:contents">
          <label className="block">
            <span className="sr-only">Quantity</span>
            <input
              inputMode="decimal"
              value={item.quantity}
              onChange={(e) => onChange({ ...item, quantity: e.target.value })}
              placeholder="Qty"
              className="field px-2.5 text-center font-semibold"
            />
          </label>
          <label className="block">
            <span className="sr-only">Unit</span>
            <select
              value={item.unit}
              onChange={(e) => onChange({ ...item, unit: e.target.value })}
              className={`field px-2 ${item.unit ? '' : 'border-amber-300 bg-amber-50 text-amber-800'}`}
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
              placeholder="Rate Rs"
              className="field px-2.5"
            />
          </label>
        </div>

        <span className="hidden text-right text-sm font-semibold text-slate-800 md:block">
          {amount ? formatMoney(amount) : <span className="font-normal text-slate-300">—</span>}
        </span>

        <button
          type="button"
          onClick={onRemove}
          aria-label={`Remove line ${index + 1}`}
          title="Remove line"
          className="row-start-1 col-start-2 flex h-8 w-8 items-center justify-center rounded-lg text-slate-300 transition hover:bg-rose-50 hover:text-rose-600 md:col-start-auto md:row-start-auto"
        >
          <Icon name="trash" className="h-4 w-4" />
        </button>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs md:pl-[36px]">
        <span className={`pill ${badge.cls}`}>{badge.text}</span>
        {s?.raw_phrase && (
          <span className="text-slate-400">
            from{' '}
            <q dir="auto" className="font-medium text-slate-600">
              {s.raw_phrase}
            </q>
          </span>
        )}
        {norm && <span className="pill bg-slate-100 text-slate-600">{norm}</span>}
        {dirty && s && <span className="text-slate-400">edited</span>}
        {amount ? <span className="font-semibold text-slate-700 md:hidden">{formatMoney(amount)}</span> : null}
        <input
          dir="auto"
          value={item.note}
          onChange={(e) => onChange({ ...item, note: e.target.value })}
          placeholder="+ Add a note (brand, size…)"
          aria-label="Line note"
          className="min-w-40 flex-1 rounded-md border border-transparent bg-transparent px-1.5 py-1 text-xs text-slate-600 outline-none placeholder:text-slate-300 hover:border-slate-200 focus:border-brand-400 focus:bg-white"
        />
      </div>

      {(blocking.length > 0 || hints.length > 0) && (
        <ul className="mt-2 space-y-1 text-xs md:pl-[36px]">
          {blocking.map((m) => (
            <li key={m} className="flex items-center gap-1.5 font-medium text-amber-800">
              <Icon name="alert" className="h-3.5 w-3.5 shrink-0" /> {m}
            </li>
          ))}
          {hints.map((w) => (
            <li key={w.code} className="flex items-center gap-1.5 text-slate-500">
              <Icon name="info" className="h-3.5 w-3.5 shrink-0" /> {w.message}
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}
