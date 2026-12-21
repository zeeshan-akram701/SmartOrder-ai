import { navigate } from '../../app/useHashRoute'
import { Icon } from '../../components/Icon'
import { statusOf } from '../../components/status'
import { InputBadge } from '../../components/ui'
import { formatDateTime } from '../../lib/format'
import type { OrderRequest } from '../../types/api'
import { orderPath, orderTitle } from './orderLinks'

/** One order as a compact row (home page list) or a card (orders page), with a delete button. */
export function OrderCard({ r, compact = false, onDelete }: { r: OrderRequest; compact?: boolean; onDelete?: () => void }) {
  const path = orderPath(r)
  const st = statusOf(r.status)
  return (
    <div
      className={`group flex items-center gap-1 transition ${
        compact ? 'rounded-xl hover:bg-slate-50' : 'card pr-2 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md'
      }`}
    >
      <button
        disabled={!path}
        onClick={() => path && navigate(path)}
        className={`flex min-w-0 flex-1 items-center gap-3 rounded-xl text-left outline-none focus-visible:ring-4 focus-visible:ring-brand-100 disabled:cursor-default ${
          compact ? 'px-2 py-2.5' : 'p-4 pr-2'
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
        {!compact && path && <Icon name="chevron" className="h-4 w-4 shrink-0 -rotate-90 text-slate-300 group-hover:text-slate-500" />}
      </button>
      {onDelete && (
        <button
          type="button"
          onClick={onDelete}
          aria-label={`Delete order ${r.order_number ?? ''}`.trim()}
          title="Delete order"
          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-300 transition hover:bg-rose-50 hover:text-rose-600 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-rose-100 ${
            compact ? 'mr-1 sm:opacity-0 sm:group-hover:opacity-100' : ''
          }`}
        >
          <Icon name="trash" className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}
