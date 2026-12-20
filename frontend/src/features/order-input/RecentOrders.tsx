import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { formatDateTime } from '../../lib/format'
import { api } from '../../services/api'
import type { OrderRequest } from '../../types/api'

export function RecentOrders() {
  const [rows, setRows] = useState<OrderRequest[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    api.recentOrders().then(setRows).catch(() => setFailed(true))
  }, [])

  return (
    <aside className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">Recent orders</h2>
      {failed && <p className="mt-3 text-sm text-stone-500">Could not load recent orders.</p>}
      {rows && rows.length === 0 && <p className="mt-3 text-sm text-stone-500">No orders yet.</p>}
      <ul className="mt-3 divide-y divide-stone-100">
        {rows?.map((r) => (
          <li key={r.id}>
            <button
              disabled={!r.draft_id}
              onClick={() =>
                navigate(r.status === 'confirmed' ? `/drafts/${r.draft_id}/receipt` : `/drafts/${r.draft_id}`)
              }
              className="w-full py-2.5 text-left hover:bg-stone-50"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-stone-500">{r.order_number}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                    r.status === 'confirmed' ? 'bg-brand-50 text-brand-700' : 'bg-amber-50 text-amber-700'
                  }`}
                >
                  {r.status === 'confirmed' ? 'Confirmed' : 'Needs review'}
                </span>
              </div>
              <p dir="auto" className="mt-0.5 truncate text-sm text-stone-800">
                {r.customer_name || r.raw_text}
              </p>
              <p className="text-xs text-stone-400">
                {r.item_count} items · {formatDateTime(r.created_at)}
              </p>
            </button>
          </li>
        ))}
      </ul>
    </aside>
  )
}
