import { useEffect, useMemo, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { Icon } from '../../components/Icon'
import { InputBadge, Loading, PageHeader, Spinner, Stepper } from '../../components/ui'
import { formatMoney, formatNumber } from '../../lib/format'
import { api } from '../../services/api'
import { DeleteOrderDialog } from '../orders/DeleteOrderDialog'
import type { Draft, Product, Unit } from '../../types/api'
import { blankItem, isDirty, localProblems, toEditable, toUpdate, type EditableItem } from './editable'
import { ItemRow } from './ItemRow'

export function DraftEditorPage({ draftId }: { draftId: string }) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [items, setItems] = useState<EditableItem[]>([])
  const [customer, setCustomer] = useState('')
  const [note, setNote] = useState('')
  const [units, setUnits] = useState<Unit[]>([])
  const [catalogue, setCatalogue] = useState<Product[]>([])
  const [checked, setChecked] = useState(false)
  const [busy, setBusy] = useState<'save' | 'confirm' | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [showSource, setShowSource] = useState(true)
  const [deleting, setDeleting] = useState(false)

  function load(d: Draft) {
    setDraft(d)
    setItems(d.items.map(toEditable))
    setCustomer(d.customer_name ?? '')
    setNote(d.note ?? '')
  }

  useEffect(() => {
    Promise.all([api.getDraft(draftId), api.units(), api.products()])
      .then(([d, u, p]) => {
        if (d.status === 'confirmed') navigate(`/drafts/${d.id}/receipt`)
        load(d)
        setUnits(u)
        setCatalogue(p)
      })
      .catch(setError)
  }, [draftId])

  const removedLines = draft ? draft.items.length !== items.filter((i) => i.id).length : false
  const dirty =
    !!draft &&
    (removedLines ||
      items.some(isDirty) ||
      (customer.trim() || null) !== draft.customer_name ||
      (note.trim() || null) !== draft.note)

  const problemCount = useMemo(
    () =>
      items.filter((i) =>
        isDirty(i) ? localProblems(i).length > 0 : (i.server?.warnings ?? []).some((w) => w.blocking),
      ).length,
    [items],
  )
  // Weight of lines whose saved quantity ended up in kg (tura/bori/pao are converted).
  // A line counts while its quantity and unit are still what the server converted (editing a rate is fine).
  const kg = items.reduce((sum, i) => {
    const s = i.server
    const same = s && s.unit_original === i.unit && String(s.quantity_original ?? '') === i.quantity.trim()
    return same && s.unit_normalized === 'kg' ? sum + (s.quantity_normalized ?? 0) : sum
  }, 0)
  const total = items.reduce((sum, i) => sum + (Number(i.rate) * Number(i.quantity) || 0), 0)
  const canConfirm = items.length > 0 && problemCount === 0 && checked && busy === null

  async function save(): Promise<Draft | null> {
    if (!draft) return null
    setBusy('save')
    setError(null)
    try {
      const saved = await api.updateDraft(draft.id, toUpdate(draft, items, customer, note))
      load(saved)
      return saved
    } catch (e) {
      setError(e)
      return null
    } finally {
      setBusy(null)
    }
  }

  async function confirm() {
    if (!draft) return
    let current: Draft | null = draft
    if (dirty) current = await save()
    if (!current) return
    if (!current.can_confirm) {
      setError(new Error('Some lines still need attention. Fix the highlighted lines and try again.'))
      return
    }
    setBusy('confirm')
    setError(null)
    try {
      const confirmed = await api.confirmDraft(current.id)
      navigate(`/drafts/${confirmed.id}/receipt`)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(null)
    }
  }

  if (!draft) {
    return error ? <ErrorBanner error={error} /> : <Loading text="Loading draft…" />
  }

  const sourceLabel =
    draft.input_type === 'voice' ? 'Checked voice-note text' : draft.input_type === 'image' ? 'Checked photo text' : 'Original message'

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={<Stepper current="Review" skipText={draft.input_type === 'text'} />}
        title="Check the order"
        actions={
          <>
            <span className="self-center rounded-lg bg-white px-2.5 py-1 font-mono text-xs text-slate-500 ring-1 ring-slate-200">
              {draft.order_number} · v{draft.version}
            </span>
            <button
              onClick={() => setDeleting(true)}
              disabled={busy !== null}
              className="btn-secondary py-1.5 text-rose-600 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
            >
              <Icon name="trash" className="h-4 w-4" /> Delete order
            </button>
          </>
        }
      >
        SmartOrder read the message and suggested these lines. Fix anything that is wrong. Nothing is final until you
        confirm.
      </PageHeader>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 2xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0 space-y-5">
          {draft.source_text && (
            <div className="card overflow-hidden">
              <button
                onClick={() => setShowSource((s) => !s)}
                className="flex w-full items-center gap-3 px-4 py-3 text-left"
                aria-expanded={showSource}
              >
                <InputBadge type={draft.input_type} size="sm" />
                <span className="flex-1 text-sm font-medium text-slate-700">{sourceLabel}</span>
                <Icon name="chevron" className={`h-4 w-4 text-slate-400 transition ${showSource ? 'rotate-180' : ''}`} />
              </button>
              {showSource && (
                <p dir="auto" className="whitespace-pre-wrap border-t border-slate-100 bg-slate-50/50 px-4 py-3 text-slate-700">
                  {draft.source_text}
                </p>
              )}
            </div>
          )}

          <div className="card grid gap-4 p-4 sm:grid-cols-2">
            <label className="block">
              <span className="label">Customer / shop name (optional)</span>
              <input
                dir="auto"
                value={customer}
                onChange={(e) => setCustomer(e.target.value)}
                placeholder="e.g. Bismillah General Store"
                className="field mt-1"
              />
            </label>
            <label className="block">
              <span className="label">Order note (optional)</span>
              <input dir="auto" value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. deliver before Friday" className="field mt-1" />
            </label>
          </div>

          <section className="card overflow-visible">
            <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-800">
                Order lines <span className="ml-1 font-normal text-slate-400">{items.length}</span>
              </h2>
              <Legend />
            </div>

            {/* Column titles (wide screens only; on phones each line stacks) */}
            <div className="hidden grid-cols-[24px_minmax(0,1fr)_76px_128px_96px_92px_32px] gap-3 border-b border-slate-100 bg-slate-50/70 px-4 py-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400 md:grid">
              <span>#</span>
              <span>Product</span>
              <span>Qty</span>
              <span>Unit</span>
              <span>Rate</span>
              <span className="text-right">Amount</span>
              <span />
            </div>

            {items.length === 0 && (
              <p className="px-4 py-10 text-center text-sm text-slate-400">No items were found in the message. Add them below.</p>
            )}
            <ul className="divide-y divide-slate-100">
              {items.map((item, idx) => (
                <ItemRow
                  key={item.key}
                  index={idx}
                  item={item}
                  units={units}
                  catalogue={catalogue}
                  onChange={(next) => setItems((all) => all.map((x) => (x.key === item.key ? next : x)))}
                  onRemove={() => setItems((all) => all.filter((x) => x.key !== item.key))}
                />
              ))}
            </ul>
            <div className="border-t border-slate-100 p-3">
              <button onClick={() => setItems((all) => [...all, blankItem()])} className="btn-ghost w-full border border-dashed border-slate-200 hover:border-brand-300 hover:bg-brand-50/50 hover:text-brand-700">
                <Icon name="plus" className="h-4 w-4" /> Add a line
              </button>
            </div>
          </section>

          {draft.ignored_phrases.length > 0 && (
            <p className="flex flex-wrap items-center gap-1.5 text-sm text-slate-500">
              <Icon name="info" className="h-4 w-4 text-slate-400" />
              Skipped, they don't look like order items:
              {draft.ignored_phrases.map((p) => (
                <q key={p} dir="auto" className="rounded-md bg-slate-100 px-1.5 py-0.5 text-slate-600">
                  {p}
                </q>
              ))}
            </p>
          )}
        </div>

        {/* Summary: right column on very wide screens, a sticky bar at the bottom otherwise */}
        <aside className="sticky bottom-3 z-10 self-end 2xl:top-8 2xl:bottom-auto 2xl:self-start">
          <div className="card p-3 shadow-lg sm:p-4 shadow-slate-900/5 2xl:shadow-none">
            <h2 className="mb-3 hidden text-sm font-semibold text-slate-800 2xl:block">Summary</h2>
            <div className="flex flex-col gap-2.5 md:flex-row md:flex-wrap md:items-center 2xl:flex-col 2xl:flex-nowrap 2xl:items-stretch">
              <dl className="flex justify-between gap-2 md:justify-start md:gap-6 md:text-left 2xl:grid 2xl:grid-cols-1 2xl:gap-0 2xl:divide-y 2xl:divide-slate-100">
                <SummaryRow label="Lines" value={String(items.length)} />
                <SummaryRow label="Weight" value={kg > 0 ? `${formatNumber(Math.round(kg * 1000) / 1000)} kg` : '—'} />
                <SummaryRow label="Total" value={total > 0 ? formatMoney(total) : '—'} strong />
              </dl>

              {problemCount > 0 ? (
                <p className="flex items-center gap-2 rounded-xl bg-amber-50 px-3 py-1.5 text-sm font-medium text-amber-800 md:py-2">
                  <Icon name="alert" className="h-4 w-4 shrink-0" /> {problemCount} line{problemCount > 1 ? 's need' : ' needs'} attention
                </p>
              ) : items.length > 0 ? (
                <p className="flex items-center gap-2 rounded-xl bg-brand-50 px-3 py-1.5 text-sm font-medium text-brand-800 md:py-2">
                  <Icon name="check" className="h-4 w-4 shrink-0" /> All lines look complete
                </p>
              ) : null}

              <label className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 md:ml-auto 2xl:ml-0 2xl:py-2.5">
                <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} className="h-4 w-4 accent-brand-600" />
                I have checked every line
              </label>

              <div className="grid grid-cols-2 gap-2 md:flex 2xl:grid 2xl:grid-cols-1">
                <button onClick={save} disabled={!dirty || busy !== null} className="btn-secondary 2xl:order-2">
                  {busy === 'save' ? 'Saving…' : dirty ? 'Save changes' : 'Saved'}
                </button>
                <button onClick={confirm} disabled={!canConfirm} className="btn-primary 2xl:order-1">
                  {busy === 'confirm' ? <Spinner /> : <Icon name="check" className="h-4 w-4" />}
                  {busy === 'confirm' ? 'Confirming…' : 'Confirm order'}
                </button>
              </div>
            </div>
            {dirty && <p className="mt-2 text-xs text-slate-400 2xl:text-center">You have unsaved changes</p>}
          </div>
          {error ? (
            <div className="mt-3">
              <ErrorBanner error={error} />
            </div>
          ) : null}
        </aside>
      </div>

      <DeleteOrderDialog
        order={deleting ? { requestId: draft.request_id, orderNumber: draft.order_number, confirmed: false } : null}
        onClose={() => setDeleting(false)}
        onDeleted={() => navigate('/orders')}
      />
    </div>
  )
}

function SummaryRow({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="2xl:flex 2xl:items-center 2xl:justify-between 2xl:rounded-none 2xl:py-2">
      <dt className="text-[11px] text-slate-400 2xl:text-sm 2xl:text-slate-500">{label}</dt>
      <dd className={`text-sm ${strong ? 'font-bold text-slate-900' : 'font-semibold text-slate-700'}`}>{value}</dd>
    </div>
  )
}

function Legend() {
  const dots = [
    ['bg-sky-400', 'AI matched'],
    ['bg-amber-400', 'Choose'],
    ['bg-rose-400', 'Unknown'],
    ['bg-brand-500', 'You'],
  ]
  return (
    <div className="hidden items-center gap-3 text-[11px] text-slate-400 sm:flex">
      {dots.map(([c, t]) => (
        <span key={t} className="flex items-center gap-1">
          <span className={`h-2 w-2 rounded-full ${c}`} /> {t}
        </span>
      ))}
    </div>
  )
}
