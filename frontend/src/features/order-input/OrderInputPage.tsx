import { useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { Icon, type IconName } from '../../components/Icon'
import { PageHeader, Spinner, Stepper } from '../../components/ui'
import { api } from '../../services/api'
import { PhotoInput, VoiceInput } from './MediaInput'
import { RecentOrders } from './RecentOrders'

const EXAMPLES = [
  { label: 'Roman Urdu', text: '2 ture cheeni, 5 kg aata aur 1 darjan anday' },
  { label: 'اردو', text: '۲ توڑے چینی اور پانچ کلو آٹا، ایک پیٹی تیل' },
  { label: 'List', text: '1) 1 peti oil\n2) do bori atta\n3) 1 darjan sabun\n4) haldi 1 pao' },
  { label: 'English', text: '3 kg red lentils, 2 packets tea and 6 bottles water' },
]

type Mode = 'text' | 'voice' | 'image'

const MODES: { key: Mode; label: string; hint: string; icon: IconName; on: string }[] = [
  { key: 'text', label: 'Type', hint: 'Paste or write', icon: 'type', on: 'bg-violet-50 text-violet-600' },
  { key: 'voice', label: 'Speak', hint: 'Record or voice note', icon: 'mic', on: 'bg-rose-50 text-rose-600' },
  { key: 'image', label: 'Photo', hint: 'Handwritten list', icon: 'camera', on: 'bg-sky-50 text-sky-600' },
]

export function OrderInputPage() {
  const [mode, setMode] = useState<Mode>('text')
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function submit() {
    if (!text.trim()) return
    setBusy(true)
    setError(null)
    try {
      const { draft } = await api.createTextOrder(text)
      navigate(`/drafts/${draft.id}`)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow={<Stepper current="Input" skipText={mode === 'text'} />} title="New order">
        Type it, say it, or snap a photo. Urdu, English and Roman Urdu all work. You check every line before
        anything is final.
      </PageHeader>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <section className="card p-4 sm:p-6">
          <div role="tablist" aria-label="Input type" className="grid grid-cols-3 gap-2 sm:gap-3">
            {MODES.map((m) => {
              const on = mode === m.key
              return (
                <button
                  key={m.key}
                  role="tab"
                  aria-selected={on}
                  onClick={() => setMode(m.key)}
                  className={`flex flex-col items-center gap-2 rounded-2xl border p-3 outline-none focus-visible:ring-4 focus-visible:ring-brand-100 text-center transition sm:flex-row sm:p-3.5 sm:text-left ${
                    on
                      ? 'border-brand-300 bg-brand-50/40 ring-4 ring-brand-50'
                      : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50/60'
                  }`}
                >
                  <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${on ? m.on : 'bg-slate-100 text-slate-400'}`}>
                    <Icon name={m.icon} />
                  </span>
                  <span>
                    <span className={`block text-sm font-semibold ${on ? 'text-slate-900' : 'text-slate-600'}`}>{m.label}</span>
                    <span className="hidden text-xs text-slate-400 sm:block">{m.hint}</span>
                  </span>
                </button>
              )
            })}
          </div>

          {mode === 'text' ? (
            <div className="mt-5">
              <label htmlFor="order-text" className="sr-only">
                Order text
              </label>
              <textarea
                id="order-text"
                dir="auto"
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submit()
                }}
                rows={7}
                maxLength={4000}
                placeholder="e.g. 2 ture cheeni, 5 kg aata aur 1 darjan anday"
                className="field resize-y rounded-2xl bg-slate-50/60 p-4 text-base leading-relaxed focus:bg-white"
              />
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <span className="text-xs font-medium text-slate-400">Try an example</span>
                {EXAMPLES.map((ex) => (
                  <button
                    key={ex.label}
                    onClick={() => setText(ex.text)}
                    className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
                  >
                    {ex.label}
                  </button>
                ))}
              </div>
              <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-5">
                <button onClick={submit} disabled={busy || !text.trim()} className="btn-primary px-5">
                  {busy ? <Spinner /> : <Icon name="sparkle" className="h-4 w-4" />}
                  {busy ? 'Reading order…' : 'Make order draft'}
                </button>
                <span className="hidden text-xs text-slate-400 sm:inline">
                  or press <kbd className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-sans">Ctrl</kbd> +{' '}
                  <kbd className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-sans">Enter</kbd>
                </span>
              </div>
              {error ? (
                <div className="mt-4">
                  <ErrorBanner error={error} />
                </div>
              ) : null}
            </div>
          ) : mode === 'voice' ? (
            <VoiceInput />
          ) : (
            <PhotoInput />
          )}
        </section>

        <RecentOrders />
      </div>
    </div>
  )
}
