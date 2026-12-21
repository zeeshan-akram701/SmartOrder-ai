import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { api } from '../../services/api'
import type { OrderRequest } from '../../types/api'
import { DeleteOrderDialog } from '../orders/DeleteOrderDialog'
import { OrderCard } from '../orders/OrderCard'

export function RecentOrders() {
  const [rows, setRows] = useState<OrderRequest[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [toDelete, setToDelete] = useState<OrderRequest | null>(null)

  useEffect(() => {
    api.recentOrders(6).then(setRows).catch(() => setFailed(true))
  }, [])

  return (
    <aside className="card self-start p-4">
      <div className="flex items-center justify-between px-2">
        <h2 className="text-sm font-semibold text-slate-800">Recent orders</h2>
        {rows && rows.length > 0 && (
          <button onClick={() => navigate('/orders')} className="text-xs font-medium text-brand-700 hover:text-brand-800">
            See all
          </button>
        )}
      </div>
      {failed && <p className="mt-3 px-2 text-sm text-slate-500">Could not load recent orders.</p>}
      {rows && rows.length === 0 && <p className="mt-3 px-2 text-sm text-slate-400">No orders yet. Your first one will show up here.</p>}
      <ul className="mt-2 space-y-0.5">
        {rows?.map((r) => (
          <li key={r.id}>
            <OrderCard r={r} compact onDelete={() => setToDelete(r)} />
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
    </aside>
  )
}
