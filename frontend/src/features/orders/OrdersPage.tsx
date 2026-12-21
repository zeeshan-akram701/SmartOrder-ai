import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { Icon } from '../../components/Icon'
import { Loading, PageHeader } from '../../components/ui'
import { api } from '../../services/api'
import type { OrderRequest } from '../../types/api'
import { DeleteOrderDialog } from './DeleteOrderDialog'
import { OrderCard } from './OrderCard'

const FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'open', label: 'Needs work' },
  { key: 'confirmed', label: 'Confirmed' },
] as const
type Filter = (typeof FILTERS)[number]['key']

export function OrdersPage() {
  const [rows, setRows] = useState<OrderRequest[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [filter, setFilter] = useState<Filter>('all')
  const [toDelete, setToDelete] = useState<OrderRequest | null>(null)

  useEffect(() => {
    api.recentOrders(100).then(setRows).catch(() => setFailed(true))
  }, [])

  const shown = (rows ?? []).filter((r) =>
    filter === 'all' ? true : filter === 'confirmed' ? r.status === 'confirmed' : r.status !== 'confirmed',
  )
  const count = (f: Filter) =>
    (rows ?? []).filter((r) => (f === 'all' ? true : f === 'confirmed' ? r.status === 'confirmed' : r.status !== 'confirmed')).length

  return (
    <div className="space-y-6">
      <PageHeader
        title="Orders"
        actions={
          <button onClick={() => navigate('/')} className="btn-primary">
            <Icon name="plus" className="h-4 w-4" /> New order
          </button>
        }
      >
        Every order you started, newest first. Open one to finish checking it or to download its receipt again, or delete the ones you don't need.
      </PageHeader>

      <div className="flex gap-1 rounded-xl bg-slate-100 p-1 text-sm sm:inline-flex" role="tablist" aria-label="Filter orders">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            role="tab"
            aria-selected={filter === f.key}
            onClick={() => setFilter(f.key)}
            className={`flex-1 rounded-lg px-4 py-1.5 font-medium transition sm:flex-none ${
              filter === f.key ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            {f.label}
            {rows && <span className="ml-1.5 text-xs text-slate-400">{count(f.key)}</span>}
          </button>
        ))}
      </div>

      {failed && <p className="text-sm text-slate-500">Could not load orders. Is the backend running?</p>}
      {!rows && !failed && <Loading />}
      {rows && shown.length === 0 && (
        <div className="card flex flex-col items-center gap-2 p-10 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
            <Icon name="receipt" />
          </span>
          <p className="font-medium text-slate-700">No orders here yet</p>
          <p className="text-sm text-slate-400">New orders show up here as soon as you create them.</p>
        </div>
      )}
      <ul className="grid gap-3 md:grid-cols-2">
        {shown.map((r) => (
          <li key={r.id}>
            <OrderCard r={r} onDelete={() => setToDelete(r)} />
          </li>
        ))}
      </ul>

      <DeleteOrderDialog
        order={toDelete && { requestId: toDelete.id, orderNumber: toDelete.order_number, confirmed: toDelete.status === 'confirmed' }}
        onClose={() => setToDelete(null)}
        onDeleted={(id) => {
          setRows((all) => all?.filter((x) => x.id !== id) ?? null)
          setToDelete(null)
        }}
      />
    </div>
  )
}
