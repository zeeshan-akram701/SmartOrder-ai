import { navigate } from '../../app/useHashRoute'
import { Icon } from '../../components/Icon'
import { statusOf } from '../../components/status'
import { InputBadge } from '../../components/ui'
import { formatDateTime } from '../../lib/format'
import type { OrderRequest } from '../../types/api'
import { orderPath, orderTitle } from './orderLinks'

/** One order as a compact row (sidebar lists) or a card (orders page). */
export function OrderCard({ r, compact = false }: { r: OrderRequest; compact?: boolean }) {
  const path = orderPath(r)
  const st = statusOf(r.status)
  return (
    <button
      disabled={!path}
      onClick={() => path && navigate(path)}
      className={`group flex w-full items-center gap-3 text-left transition disabled:cursor-default ${
        compact ? 'rounded-xl px-2 py-2.5 hover:bg-slate-50' : 'card p-4 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md'
      }`}
    >
      <InputBadge type={r.input_type} size={compact ? 'sm' : 'md'} />
      <span className="min-w-0 flex-1">
        <span className="flex items-center justify-between gap-2">
          <span dir="auto" className="truncate text-sm font-medium text-slate-800">
            {orderTitle(r)}
          </span>
          <span className={`pill shrink-0 ${st.cls}`}>{st.text}</span>
        </span>
        <span className="mt-0.5 flex items-center gap-1.5 overflow-hidden whitespace-nowrap text-xs text-slate-400">
          <span className="font-mono">{r.order_number ?? '—'}</span>
          <span>·</span>
          <span>{r.item_count} items</span>
          {!compact && <span className="hidden truncate sm:inline">· {formatDateTime(r.created_at)}</span>}
        </span>
      </span>
      {!compact && path && <Icon name="chevron" className="h-4 w-4 -rotate-90 text-slate-300 group-hover:text-slate-500" />}
    </button>
  )
}
