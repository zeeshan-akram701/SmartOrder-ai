import { useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { api } from '../../services/api'
import { RecentOrders } from './RecentOrders'

const EXAMPLES = [
  { label: 'Roman Urdu', text: '2 ture cheeni, 5 kg aata aur 1 darjan anday' },
  { label: 'اردو', text: '۲ توڑے چینی اور پانچ کلو آٹا، ایک پیٹی تیل' },
  { label: 'List', text: '1) 1 peti oil\n2) do bori atta\n3) 1 darjan sabun\n4) haldi 1 pao' },
  { label: 'English', text: '3 kg red lentils, 2 packets tea and 6 bottles water' },
]

type Mode = 'text' | 'voice' | 'image'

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
    <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm sm:p-6">
        <h1 className="text-2xl font-semibold text-stone-900">New order</h1>
        <p className="mt-1 text-sm text-stone-500">
          Type the order the way the shopkeeper said it. Urdu, English or Roman Urdu all work. You
          will check every line before anything is final.
        </p>

        <div role="tablist" aria-label="Input type" className="mt-5 inline-flex rounded-xl bg-stone-100 p-1 text-sm">
          {(
            [
              ['text', 'Text'],
              ['voice', 'Voice'],
              ['image', 'Photo'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              role="tab"
              aria-selected={mode === key}
              onClick={() => setMode(key)}
              className={`rounded-lg px-4 py-1.5 font-medium transition ${
                mode === key ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-800'
              }`}
            >
              {label}
              {key !== 'text' && <span className="ml-1.5 text-[10px] uppercase text-stone-400">soon</span>}
            </button>
          ))}
        </div>

        {mode === 'text' ? (
          <div className="mt-4">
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
              className="w-full resize-y rounded-xl border border-stone-300 bg-stone-50/50 p-4 text-base leading-relaxed outline-none focus:border-brand-600 focus:bg-white focus:ring-4 focus:ring-brand-100"
            />
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-stone-500">Try:</span>
              {EXAMPLES.map((ex) => (
                <button
                  key={ex.label}
                  onClick={() => setText(ex.text)}
                  className="rounded-full border border-stone-200 bg-white px-3 py-1 text-xs text-stone-600 hover:border-brand-500 hover:text-brand-700"
                >
                  {ex.label}
                </button>
              ))}
            </div>
            <div className="mt-5 flex items-center gap-3">
              <button
                onClick={submit}
                disabled={busy || !text.trim()}
                className="rounded-xl bg-brand-700 px-5 py-2.5 font-medium text-white shadow-sm hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busy ? 'Reading order…' : 'Make order draft'}
              </button>
              <span className="text-xs text-stone-400">Ctrl + Enter</span>
            </div>
            {error ? <div className="mt-4"><ErrorBanner error={error} /></div> : null}
          </div>
        ) : (
          <div className="mt-4 rounded-xl border border-dashed border-stone-300 bg-stone-50 p-8 text-center text-sm text-stone-500">
            {mode === 'voice' ? 'Voice notes' : 'Order photos'} are coming in the next step of the
            project. For now, type the order in the Text tab.
          </div>
        )}
      </section>

      <RecentOrders />
    </div>
  )
}
