import { useEffect, useMemo, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { formatMoney } from '../../lib/format'
import { api } from '../../services/api'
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
      setError(new Error('Some lines still need attention. Fix the lines marked ⚠ and try again.'))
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
    return error ? <ErrorBanner error={error} /> : <p className="text-stone-500">Loading draft…</p>
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-mono text-xs text-stone-500">{draft.order_number} · draft v{draft.version}</p>
          <h1 className="text-2xl font-semibold text-stone-900">Check the order</h1>
          <p className="mt-1 text-sm text-stone-500">
            SmartOrder read the message and suggested these lines. Fix anything that is wrong. Nothing is
            final until you confirm.
          </p>
        </div>
      </div>

      {draft.source_text && (
        <div className="rounded-xl border border-stone-200 bg-white">
          <button
            onClick={() => setShowSource((s) => !s)}
            className="flex w-full items-center justify-between px-4 py-2.5 text-left text-sm font-medium text-stone-600"
            aria-expanded={showSource}
          >
            {draft.input_type === 'voice' ? 'Checked voice-note text' : draft.input_type === 'image' ? 'Checked photo text' : 'Original message'}
            <span aria-hidden>{showSource ? '−' : '+'}</span>
          </button>
          {showSource && (
            <p dir="auto" className="whitespace-pre-wrap border-t border-stone-100 px-4 py-3 text-stone-800">
              {draft.source_text}
            </p>
          )}
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block">
          <span className="text-xs font-medium text-stone-500">Customer / shop name (optional)</span>
          <input
            dir="auto"
            value={customer}
            onChange={(e) => setCustomer(e.target.value)}
            placeholder="e.g. Bismillah General Store"
            className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-600"
          />
        </label>
        <label className="block">
          <span className="text-xs font-medium text-stone-500">Order note (optional)</span>
          <input
            dir="auto"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. deliver before Friday"
            className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-600"
          />
        </label>
      </div>

      {draft.ignored_phrases.length > 0 && (
        <p className="text-sm text-stone-500">
          Skipped because they don't look like order items:{' '}
          {draft.ignored_phrases.map((p) => (
            <q key={p} dir="auto" className="mr-2 text-stone-700">{p}</q>
          ))}
        </p>
      )}

      {items.length === 0 && (
        <p className="rounded-xl border border-dashed border-stone-300 bg-white p-6 text-center text-sm text-stone-500">
          No items were found in the message. Add them below.
        </p>
      )}
      <ul className="space-y-3">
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
      <button
        onClick={() => setItems((all) => [...all, blankItem()])}
        className="w-full rounded-xl border border-dashed border-stone-300 py-2.5 text-sm font-medium text-stone-600 hover:border-brand-500 hover:text-brand-700"
      >
        + Add a line
      </button>

      {error ? <ErrorBanner error={error} /> : null}

      <div className="sticky bottom-3 rounded-2xl border border-stone-200 bg-white/95 p-4 shadow-lg backdrop-blur">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
          <span>
            <b>{items.length}</b> lines
          </span>
          {total > 0 && (
            <span>
              Total <b>{formatMoney(total)}</b>
            </span>
          )}
          {problemCount > 0 ? (
            <span className="font-medium text-amber-700">⚠ {problemCount} line(s) need attention</span>
          ) : (
            items.length > 0 && <span className="font-medium text-brand-700">✓ All lines look complete</span>
          )}
          {dirty && <span className="text-stone-400">Unsaved changes</span>}
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-stone-700">
            <input
              type="checkbox"
              checked={checked}
              onChange={(e) => setChecked(e.target.checked)}
              className="h-4 w-4 accent-brand-700"
            />
            I have checked every line
          </label>
          <div className="ml-auto flex gap-2">
            <button
              onClick={save}
              disabled={!dirty || busy !== null}
              className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-medium text-stone-700 hover:bg-stone-50 disabled:opacity-40"
            >
              {busy === 'save' ? 'Saving…' : 'Save changes'}
            </button>
            <button
              onClick={confirm}
              disabled={!canConfirm}
              className="rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white shadow-sm hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {busy === 'confirm' ? 'Confirming…' : 'Confirm order'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
