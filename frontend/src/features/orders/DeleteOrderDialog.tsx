import { useState } from 'react'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorBanner } from '../../components/ErrorBanner'
import { api } from '../../services/api'

interface Props {
  /** The order to delete, or null when the dialog is closed. */
  order: { requestId: string; orderNumber: string | null; confirmed: boolean } | null
  onClose: () => void
  onDeleted: (requestId: string) => void
}

/** Asks "are you sure?", then deletes the order on the server. Used on every page with a delete button. */
export function DeleteOrderDialog({ order, onClose, onDeleted }: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function remove() {
    if (!order) return
    setBusy(true)
    setError(null)
    try {
      await api.deleteOrder(order.requestId)
      onDeleted(order.requestId)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  function close() {
    setError(null)
    onClose()
  }

  return (
    <ConfirmDialog
      open={order !== null}
      title={order?.confirmed ? 'Delete this confirmed order?' : 'Delete this order?'}
      confirmText="Delete order"
      busy={busy}
      onConfirm={remove}
      onCancel={close}
    >
      <p>
        Order {order?.orderNumber && <span className="font-mono text-slate-700">{order.orderNumber}</span>}{' '}
        {order?.confirmed ? 'and its receipt will be removed for good.' : 'will be removed for good. It was never confirmed.'} This
        cannot be undone.
      </p>
      {error ? (
        <div className="mt-3">
          <ErrorBanner error={error} />
        </div>
      ) : null}
    </ConfirmDialog>
  )
}
