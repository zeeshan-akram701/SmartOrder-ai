import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { Icon } from '../../components/Icon'
import { Loading, PageHeader, Spinner, Stepper } from '../../components/ui'
import { api } from '../../services/api'
import type { IntakeResult } from '../../types/api'
import { DeleteOrderDialog } from '../orders/DeleteOrderDialog'

// Step between "machine heard/read something" and "order draft".
// Speech and handwriting recognition make mistakes, so the person fixes the
// text here first. The original machine output is kept for comparison.
export function TranscriptCheckPage({ requestId }: { requestId: string }) {
  const [data, setData] = useState<IntakeResult | null>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [showRaw, setShowRaw] = useState(false)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    api
      .getIntake(requestId)
      .then((d) => {
        if (d.draft_id) navigate(`/drafts/${d.draft_id}`)
        setData(d)
        setText(d.transcript?.suggested_text ?? '')
      })
      .catch(setError)
  }, [requestId])

  async function makeDraft() {
    setBusy(true)
    setError(null)
    try {
      const res = await api.processTranscript(requestId, text)
      navigate(`/drafts/${res.draft.id}`)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  if (!data) return error ? <ErrorBanner error={error} /> : <Loading />
  const t = data.transcript
  const isVoice = data.request.input_type === 'voice'
  const lowConfidence = t?.confidence !== null && t?.confidence !== undefined && t.confidence < 0.7
  const score = t?.confidence !== null && t?.confidence !== undefined ? Math.round(t.confidence * 100) : null

  return (
    <div className="space-y-6">
      <PageHeader eyebrow={<Stepper current="Check text" />} title={isVoice ? 'Check what was heard' : 'Check what was read'}>
        Fix any wrong words, numbers or units. One item per line works best. Next, SmartOrder turns this text into
        order lines.
      </PageHeader>

      <div className={`grid grid-cols-[minmax(0,1fr)] gap-6 ${isVoice ? 'lg:grid-cols-[360px_minmax(0,1fr)]' : 'lg:grid-cols-2'}`}>
        <div className="card self-start overflow-hidden">
          <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-3 text-sm font-medium text-slate-700">
            <Icon name={isVoice ? 'mic' : 'camera'} className={`h-4 w-4 ${isVoice ? 'text-rose-500' : 'text-sky-500'}`} />
            {isVoice ? 'Your voice note' : 'Your photo'}
          </div>
          <div className="p-4">
            {isVoice ? (
              <audio controls src={api.assetUrl(requestId)} className="w-full" />
            ) : (
              <img src={api.assetUrl(requestId)} alt="The uploaded order photo" className="max-h-[520px] w-full rounded-xl bg-slate-50 object-contain" />
            )}
          </div>
          {t && (
            <dl className="grid grid-cols-2 gap-px border-t border-slate-100 bg-slate-100 text-xs">
              <div className="bg-white px-4 py-2.5">
                <dt className="text-slate-400">Read by</dt>
                <dd className="truncate font-medium text-slate-700">{t.model ?? t.provider}</dd>
              </div>
              <div className="bg-white px-4 py-2.5">
                <dt className="text-slate-400">{score !== null ? 'Machine score' : 'Language'}</dt>
                <dd className="font-medium text-slate-700">
                  {score !== null ? (
                    <span className="flex items-center gap-2">
                      <span className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100">
                        <span
                          className={`block h-full rounded-full ${score >= 70 ? 'bg-brand-500' : 'bg-amber-400'}`}
                          style={{ width: `${score}%` }}
                        />
                      </span>
                      {score}%
                    </span>
                  ) : t.language === 'ur' ? (
                    'Urdu'
                  ) : t.language === 'en' ? (
                    'English'
                  ) : (
                    (t.language ?? '—')
                  )}
                </dd>
              </div>
            </dl>
          )}
        </div>

        <div className="card space-y-4 p-4 sm:p-5">
          {lowConfidence && (
            <p className="flex items-start gap-2 rounded-xl bg-amber-50 px-3.5 py-2.5 text-sm text-amber-800">
              <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
              The machine was not very sure about this one. Please compare carefully.
            </p>
          )}
          <div>
            <label htmlFor="transcript" className="text-sm font-semibold text-slate-800">
              Order text
            </label>
            <textarea
              id="transcript"
              dir="auto"
              rows={10}
              value={text}
              onChange={(e) => setText(e.target.value)}
              className="field mt-2 resize-y rounded-2xl p-4 text-base leading-relaxed"
            />
          </div>
          {t && t.raw_text !== t.suggested_text && (
            <div className="rounded-xl border border-slate-200 text-sm">
              <button
                onClick={() => setShowRaw((s) => !s)}
                className="flex w-full items-center justify-between px-4 py-2.5 text-left text-slate-600"
                aria-expanded={showRaw}
              >
                Exactly what the machine read (before auto-correction)
                <Icon name="chevron" className={`h-4 w-4 text-slate-400 transition ${showRaw ? 'rotate-180' : ''}`} />
              </button>
              {showRaw && (
                <pre dir="auto" className="whitespace-pre-wrap border-t border-slate-100 bg-slate-50/60 px-4 py-3 font-sans text-slate-600">
                  {t.raw_text}
                </pre>
              )}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
            <button onClick={makeDraft} disabled={busy || !text.trim()} className="btn-primary px-5">
              {busy ? <Spinner /> : null}
              {busy ? 'Making order…' : 'Make order draft'}
              {!busy && <Icon name="arrow" className="h-4 w-4" />}
            </button>
            <button onClick={() => setDeleting(true)} disabled={busy} className="btn-ghost ml-auto text-slate-400 hover:bg-rose-50 hover:text-rose-600">
              <Icon name="trash" className="h-4 w-4" /> Delete
            </button>
          </div>
          {error ? <ErrorBanner error={error} /> : null}
        </div>
      </div>

      <DeleteOrderDialog
        order={deleting ? { requestId, orderNumber: data.request.order_number, confirmed: false } : null}
        onClose={() => setDeleting(false)}
        onDeleted={() => navigate('/orders')}
      />
    </div>
  )
}
