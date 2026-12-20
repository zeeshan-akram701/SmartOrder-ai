import { forwardRef } from 'react'
import { formatDateTime, formatMoney, formatNumber, normalizedText, totalKg, unitLabel } from '../../lib/format'
import type { Draft, Unit } from '../../types/api'

// The receipt is plain HTML/CSS. The Download button turns this exact element
// into a PNG image in the browser (html-to-image), so Urdu fonts look right.

const zigzag = (side: 'top' | 'bottom') => ({
  height: 12,
  backgroundImage: `radial-gradient(circle at 8px ${side === 'top' ? '0' : '12px'}, transparent 7px, #ffffff 7.5px)`,
  backgroundSize: '16px 12px',
  backgroundRepeat: 'repeat-x',
})

export const Receipt = forwardRef<HTMLDivElement, { draft: Draft; units: Unit[] }>(function Receipt(
  { draft, units },
  ref,
) {
  const kg = totalKg(draft)
  const unitUr = (code: string | null) => units.find((u) => u.code === code)?.label_ur ?? ''

  return (
    <div ref={ref} data-testid="receipt" className="inline-block bg-[#efece4] p-6">
      <div className="w-[400px] drop-shadow-sm">
        <div style={zigzag('top')} />
        <div className="bg-white px-7 pb-6 pt-4 text-stone-800">
          {/* Header */}
          <div className="text-center">
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-brand-700">
              <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden>
                <path d="M9 11h14l-1.6 9.2a2 2 0 0 1-2 1.8h-6.8a2 2 0 0 1-2-1.8z" fill="#fff" />
                <path d="M12.5 11V9.5a3.5 3.5 0 0 1 7 0V11" stroke="#fff" strokeWidth="2" fill="none" />
              </svg>
            </div>
            <p className="mt-2 text-lg font-bold tracking-tight text-stone-900">SmartOrder AI</p>
            <p className="text-[11px] uppercase tracking-[0.2em] text-stone-500">Order receipt</p>
            <p className="urdu text-sm text-stone-500" style={{ direction: 'rtl' }}>آرڈر کی رسید</p>
          </div>

          <div className="mt-3 space-y-0.5 border-y border-dashed border-stone-300 py-3 text-[13px]">
            <Row label="Order no." value={<span className="font-mono font-semibold">{draft.order_number}</span>} />
            <Row label="Date" value={formatDateTime(draft.confirmed_at ?? draft.updated_at)} />
            {draft.customer_name && <Row label="Customer" value={<span dir="auto" className="font-semibold">{draft.customer_name}</span>} />}
            <Row
              label="Status"
              value={
                draft.status === 'confirmed' ? (
                  <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-brand-700">
                    ✓ Confirmed
                  </span>
                ) : (
                  <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-bold uppercase text-amber-700">Draft</span>
                )
              }
            />
          </div>

          {/* Items */}
          <div className="mt-3 flex text-[10px] font-semibold uppercase tracking-wider text-stone-400">
            <span className="flex-1">Item</span>
            <span className="w-28 text-right">Qty</span>
            {draft.total_amount !== null && <span className="w-24 text-right">Amount</span>}
          </div>
          <ol className="mt-1 divide-y divide-stone-100">
            {draft.items.map((item, i) => {
              const norm = normalizedText(item)
              return (
                <li key={item.id} className="flex items-start gap-1 py-2 text-[13px]">
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold leading-snug text-stone-900">
                      <span className="mr-1 font-mono text-[11px] font-normal text-stone-400">{i + 1}.</span>
                      {item.product?.name ?? '—'}
                    </p>
                    {item.product?.name_urdu && (
                      <p className="urdu -mt-0.5 text-[12px] text-stone-500" style={{ direction: 'rtl', textAlign: 'left', lineHeight: 1.9 }}>
                        {item.product.name_urdu}
                      </p>
                    )}
                    {item.note && <p dir="auto" className="text-[11px] italic text-stone-500">{item.note}</p>}
                  </div>
                  <div className="w-28 text-right">
                    <p className="font-semibold">
                      {formatNumber(item.quantity_original)} {unitLabel(item.unit_original, units)}
                    </p>
                    <p className="urdu text-[11px] text-stone-400" style={{ lineHeight: 1.8 }}>{unitUr(item.unit_original)}</p>
                    {norm && <p className="text-[11px] font-medium text-brand-700">{norm}</p>}
                  </div>
                  {draft.total_amount !== null && (
                    <div className="w-24 text-right">
                      <p className="font-semibold">{item.amount !== null ? formatMoney(item.amount) : '—'}</p>
                      {item.rate !== null && (
                        <p className="text-[11px] text-stone-400">@ {formatMoney(item.rate)}</p>
                      )}
                    </div>
                  )}
                </li>
              )
            })}
          </ol>

          {/* Totals */}
          <div className="mt-2 space-y-1 border-t-2 border-stone-800 pt-3 text-[13px]">
            <Row label="Total lines" value={<b>{draft.items.length}</b>} />
            {kg !== null && <Row label="Total weight" value={<b>{formatNumber(kg)} kg</b>} />}
            {draft.total_amount !== null && (
              <div className="flex items-center justify-between pt-1 text-base">
                <span className="font-semibold">Total</span>
                <span className="font-bold text-stone-900">{formatMoney(draft.total_amount)}</span>
              </div>
            )}
          </div>

          {draft.note && (
            <p dir="auto" className="mt-3 rounded-lg bg-stone-50 px-3 py-2 text-[12px] text-stone-600">
              <b>Note:</b> {draft.note}
            </p>
          )}

          <div className="mt-4 border-t border-dashed border-stone-300 pt-3 text-center text-[10.5px] leading-relaxed text-stone-400">
            <p>Prepared by SmartOrder AI and checked by the customer.</p>
            <p>Rates are as entered by the user. Shukriya!</p>
            <Barcode value={draft.order_number} />
          </div>
        </div>
        <div style={zigzag('bottom')} />
      </div>
    </div>
  )
})

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-stone-500">{label}</span>
      <span className="text-right">{value}</span>
    </div>
  )
}

/** Decorative barcode drawn from the order number (not scannable). */
function Barcode({ value }: { value: string }) {
  const bars: number[] = []
  for (const ch of value) {
    const c = ch.charCodeAt(0)
    bars.push((c % 3) + 1, ((c >> 2) % 2) + 1)
  }
  let x = 0
  return (
    <svg viewBox={`0 0 ${bars.reduce((a, b) => a + b + 1, 0)} 20`} className="mx-auto mt-2 h-8 w-48" aria-hidden>
      {bars.map((w, i) => {
        const rect = i % 2 === 0 ? <rect key={i} x={x} y={0} width={w} height={20} fill="#44403c" /> : null
        x += w + 1
        return rect
      })}
    </svg>
  )
}
