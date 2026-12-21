import { toPng } from 'html-to-image'
import { useEffect, useRef, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { Icon } from '../../components/Icon'
import { Loading, PageHeader, Spinner, Stepper } from '../../components/ui'
import { api } from '../../services/api'
import type { Draft, Unit } from '../../types/api'
import { DeleteOrderDialog } from '../orders/DeleteOrderDialog'
import { Receipt } from './Receipt'

export function ReceiptPage({ draftId }: { draftId: string }) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [units, setUnits] = useState<Unit[]>([])
  const [error, setError] = useState<unknown>(null)
  const [downloading, setDownloading] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    Promise.all([api.getDraft(draftId), api.units()])
      .then(([d, u]) => {
        if (d.status !== 'confirmed') {
          navigate(`/drafts/${d.id}`)
          return
        }
        setDraft(d)
        setUnits(u)
      })
      .catch(setError)
  }, [draftId])

  async function download() {
    if (!ref.current || !draft) return
    setDownloading(true)
    setError(null)
    try {
      await document.fonts.ready
      const dataUrl = await toPng(ref.current, { pixelRatio: 2, cacheBust: true })
      const a = document.createElement('a')
      a.href = dataUrl
      a.download = `${draft.order_number}.png`
      a.click()
    } catch (e) {
      setError(e instanceof Error ? e : new Error('Could not create the image.'))
    } finally {
      setDownloading(false)
    }
  }

  if (!draft) return error ? <ErrorBanner error={error} /> : <Loading text="Loading receipt…" />

  return (
    <div className="space-y-6">
      <PageHeader eyebrow={<Stepper current="Receipt" skipText={draft.input_type === 'text'} />} title="Order receipt">
        This order is confirmed and saved. Download the receipt to share it on WhatsApp.
      </PageHeader>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[auto_minmax(0,1fr)]">
        <div className="-mx-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
          <div className="inline-block overflow-hidden rounded-2xl ring-1 ring-slate-200/80">
            <Receipt ref={ref} draft={draft} units={units} />
          </div>
        </div>

        <div className="space-y-4 lg:max-w-sm">
          <div className="card overflow-hidden">
            <div className="flex items-center gap-3 bg-gradient-to-br from-brand-50 to-white px-5 py-4">
              <span className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-600 text-white ring-4 ring-brand-100">
                <Icon name="check" className="h-5 w-5" strokeWidth={2.5} />
              </span>
              <div>
                <p className="font-semibold text-slate-900">Order confirmed</p>
                <p className="font-mono text-xs text-slate-500">{draft.order_number}</p>
              </div>
            </div>
            <div className="space-y-3 p-5 pt-4">
              <p className="text-sm text-slate-500">Save the receipt as a picture to share or keep for next time.</p>
              <button onClick={download} disabled={downloading} className="btn-primary w-full">
                {downloading ? <Spinner /> : <Icon name="download" className="h-4 w-4" />}
                {downloading ? 'Preparing image…' : 'Download receipt (PNG)'}
              </button>
              <button onClick={() => navigate('/')} className="btn-secondary w-full">
                <Icon name="plus" className="h-4 w-4" /> Start a new order
              </button>
            </div>
          </div>

          {draft.integration && (
            <div className="card flex gap-3 p-4 text-sm">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-400">
                <Icon name="arrow" className="h-4 w-4" />
              </span>
              <div>
                <p className="font-medium text-slate-800">MaalHub</p>
                <p className="mt-0.5 text-slate-500">
                  {draft.integration.status === 'not_configured'
                    ? 'Not connected yet. This order is saved in SmartOrder only.'
                    : (draft.integration.message ?? draft.integration.status)}
                </p>
              </div>
            </div>
          )}
          {error ? <ErrorBanner error={error} /> : null}
          <button
            onClick={() => setDeleting(true)}
            className="btn-ghost w-full text-slate-400 hover:bg-rose-50 hover:text-rose-600"
          >
            <Icon name="trash" className="h-4 w-4" /> Delete this order
          </button>
        </div>
      </div>

      <DeleteOrderDialog
        order={deleting ? { requestId: draft.request_id, orderNumber: draft.order_number, confirmed: true } : null}
        onClose={() => setDeleting(false)}
        onDeleted={() => navigate('/orders')}
      />
    </div>
  )
}
