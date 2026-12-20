import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { api } from '../../services/api'
import type { IntakeResult } from '../../types/api'

// Step between "machine heard/read something" and "order draft".
// Speech and handwriting recognition make mistakes, so the person fixes the
// text here first. The original machine output is kept for comparison.
export function TranscriptCheckPage({ requestId }: { requestId: string }) {
  const [data, setData] = useState<IntakeResult | null>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [showRaw, setShowRaw] = useState(false)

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

  if (!data) return error ? <ErrorBanner error={error} /> : <p className="text-stone-500">Loading…</p>
  const t = data.transcript
  const isVoice = data.request.input_type === 'voice'
  const lowConfidence = t?.confidence !== null && t?.confidence !== undefined && t.confidence < 0.7

  return (
    <div className="space-y-5">
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-stone-500">Step 1 of 2</p>
        <h1 className="text-2xl font-semibold text-stone-900">
          {isVoice ? 'Check what was heard' : 'Check what was read'}
        </h1>
        <p className="mt-1 text-sm text-stone-500">
          Fix any wrong words, numbers or units below. Write one item per line if you like. Next, SmartOrder turns
          this text into order lines.
        </p>
      </div>

      <div className={`grid gap-5 ${isVoice ? '' : 'lg:grid-cols-2'}`}>
        <div className="rounded-2xl border border-stone-200 bg-white p-4">
          {isVoice ? (
            <audio controls src={api.assetUrl(requestId)} className="w-full" />
          ) : (
            <img src={api.assetUrl(requestId)} alt="The uploaded order photo" className="max-h-[520px] w-full rounded-lg object-contain" />
          )}
          {t && (
            <p className="mt-3 text-xs text-stone-500">
              Read by {t.model ?? t.provider}
              {t.language ? ` · language: ${t.language === 'ur' ? 'Urdu' : t.language === 'en' ? 'English' : t.language}` : ''}
              {t.duration_seconds ? ` · ${t.duration_seconds.toFixed(1)} s` : ''}
              {t.confidence !== null ? ` · score ${(t.confidence * 100).toFixed(0)}%` : ''}
            </p>
          )}
        </div>

        <div className="space-y-3">
          {lowConfidence && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
              The machine was not very sure about this one. Please compare carefully.
            </p>
          )}
          <label htmlFor="transcript" className="text-sm font-medium text-stone-700">
            Order text
          </label>
          <textarea
            id="transcript"
            dir="auto"
            rows={10}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="w-full resize-y rounded-xl border border-stone-300 bg-white p-4 text-base leading-relaxed outline-none focus:border-brand-600 focus:ring-4 focus:ring-brand-100"
          />
          {t && t.raw_text !== t.suggested_text && (
            <div className="rounded-xl border border-stone-200 bg-white text-sm">
              <button onClick={() => setShowRaw((s) => !s)} className="w-full px-4 py-2 text-left text-stone-600" aria-expanded={showRaw}>
                {showRaw ? '−' : '+'} Exactly what the machine read (before auto-correction)
              </button>
              {showRaw && <pre dir="auto" className="whitespace-pre-wrap border-t border-stone-100 px-4 py-3 font-sans text-stone-700">{t.raw_text}</pre>}
            </div>
          )}
          <button
            onClick={makeDraft}
            disabled={busy || !text.trim()}
            className="rounded-xl bg-brand-700 px-5 py-2.5 font-medium text-white shadow-sm hover:bg-brand-800 disabled:opacity-50"
          >
            {busy ? 'Making order…' : 'Make order draft →'}
          </button>
          {error ? <ErrorBanner error={error} /> : null}
        </div>
      </div>
    </div>
  )
}
