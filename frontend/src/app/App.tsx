import { OrderInputPage } from '../features/order-input/OrderInputPage'
import { DraftEditorPage } from '../features/order-confirmation/DraftEditorPage'
import { ReceiptPage } from '../features/receipt/ReceiptPage'
import { TranscriptCheckPage } from '../features/transcript-check/TranscriptCheckPage'
import { navigate, useHashRoute } from './useHashRoute'

export default function App() {
  const route = useHashRoute()
  return (
    <div className="min-h-screen">
      <header className="border-b border-stone-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
          <button onClick={() => navigate('/')} className="flex items-center gap-2.5 text-left">
            <img src="/favicon.svg" alt="" className="h-8 w-8" />
            <span>
              <span className="block text-base font-semibold leading-tight text-stone-900">SmartOrder AI</span>
              <span className="block text-xs text-stone-500">Kiryana orders, made neat</span>
            </span>
          </button>
          {route.name !== 'home' && (
            <button
              onClick={() => navigate('/')}
              className="rounded-lg bg-brand-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-800"
            >
              + New order
            </button>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-6 sm:py-8">
        {route.name === 'home' && <OrderInputPage />}
        {route.name === 'review' && <DraftEditorPage key={route.draftId} draftId={route.draftId} />}
        {route.name === 'receipt' && <ReceiptPage key={route.draftId} draftId={route.draftId} />}
        {route.name === 'check' && <TranscriptCheckPage key={route.requestId} requestId={route.requestId} />}
      </main>
    </div>
  )
}
