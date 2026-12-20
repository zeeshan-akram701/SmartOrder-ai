import { toPng } from 'html-to-image'
import { useEffect, useRef, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { api } from '../../services/api'
import type { Draft, Unit } from '../../types/api'
import { Receipt } from './Receipt'

export function ReceiptPage({ draftId }: { draftId: string }) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [units, setUnits] = useState<Unit[]>([])
  const [error, setError] = useState<unknown>(null)
  const [downloading, setDownloading] = useState(false)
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

  if (!draft) return error ? <ErrorBanner error={error} /> : <p className="text-stone-500">Loading receipt…</p>

  return (
    <div className="grid gap-6 lg:grid-cols-[auto_1fr]">
      <div className="overflow-x-auto">
        <Receipt ref={ref} draft={draft} units={units} />
      </div>
      <div className="space-y-4">
        <div className="rounded-2xl border border-brand-100 bg-brand-50 p-5">
          <p className="text-lg font-semibold text-brand-800">Order confirmed ✓</p>
          <p className="mt-1 text-sm text-brand-900/80">
            Download the receipt as a picture to share on WhatsApp or keep for next time.
          </p>
          <button
            onClick={download}
            disabled={downloading}
            className="mt-4 rounded-xl bg-brand-700 px-5 py-2.5 font-semibold text-white shadow-sm hover:bg-brand-800 disabled:opacity-50"
          >
            {downloading ? 'Preparing image…' : 'Download receipt (PNG)'}
          </button>
        </div>
        {draft.integration && (
          <div className="rounded-2xl border border-stone-200 bg-white p-5 text-sm">
            <p className="font-medium text-stone-800">MaalHub</p>
            <p className="mt-1 text-stone-500">
              {draft.integration.status === 'not_configured'
                ? 'Not connected yet. This order is saved in SmartOrder only.'
                : draft.integration.message ?? draft.integration.status}
            </p>
          </div>
        )}
        {error ? <ErrorBanner error={error} /> : null}
        <button
          onClick={() => navigate('/')}
          className="rounded-xl border border-stone-300 bg-white px-4 py-2 text-sm font-medium text-stone-700 hover:bg-stone-50"
        >
          + Start a new order
        </button>
      </div>
    </div>
  )
}
