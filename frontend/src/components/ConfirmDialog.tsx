import { useEffect, useRef, type ReactNode } from 'react'
import { Icon } from './Icon'
import { Spinner } from './ui'

interface Props {
  open: boolean
  title: string
  children: ReactNode
  confirmText: string
  busy?: boolean
  onConfirm: () => void
  onCancel: () => void
}

/** A small "Are you sure?" box for actions that cannot be undone (like deleting an order). */
export function ConfirmDialog({ open, title, children, confirmText, busy = false, onConfirm, onCancel }: Props) {
  const cancelRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    cancelRef.current?.focus() // the safe choice gets the focus
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !busy) onCancel()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, busy, onCancel])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center p-4 sm:items-center">
      <div className="fade-in absolute inset-0 bg-slate-900/30 backdrop-blur-[2px]" onClick={() => !busy && onCancel()} aria-hidden />
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-title"
        className="fade-in relative w-full max-w-sm rounded-2xl bg-white p-5 shadow-2xl shadow-slate-900/20"
      >
        <div className="flex gap-4">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-50 text-rose-600 ring-4 ring-rose-50/60">
            <Icon name="trash" className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <h2 id="confirm-title" className="font-semibold text-slate-900">
              {title}
            </h2>
            <div className="mt-1 text-sm text-slate-500">{children}</div>
          </div>
        </div>
        <div className="mt-5 grid grid-cols-2 gap-2">
          <button ref={cancelRef} onClick={onCancel} disabled={busy} className="btn-secondary">
            Cancel
          </button>
          <button onClick={onConfirm} disabled={busy} className="btn bg-rose-600 text-white shadow-sm hover:bg-rose-700 focus-visible:ring-rose-100">
            {busy ? <Spinner /> : <Icon name="trash" className="h-4 w-4" />}
            {busy ? 'Deleting…' : confirmText}
          </button>
        </div>
      </div>
    </div>
  )
}
