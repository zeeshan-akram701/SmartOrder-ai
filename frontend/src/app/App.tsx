import { Icon, Logo, type IconName } from '../components/Icon'
import { DraftEditorPage } from '../features/order-confirmation/DraftEditorPage'
import { OrderInputPage } from '../features/order-input/OrderInputPage'
import { OrdersPage } from '../features/orders/OrdersPage'
import { ReceiptPage } from '../features/receipt/ReceiptPage'
import { TranscriptCheckPage } from '../features/transcript-check/TranscriptCheckPage'
import { navigate, useHashRoute, type Route } from './useHashRoute'

// App shell: a slim sidebar on wide screens, a top bar + tabs on phones.
const NAV: { path: string; label: string; icon: IconName; active: (r: Route) => boolean }[] = [
  { path: '/', label: 'New order', icon: 'plus', active: (r) => r.name === 'home' },
  { path: '/orders', label: 'Orders', icon: 'list', active: (r) => r.name === 'orders' },
]

const HOW = [
  ['Give the order', 'Type, speak or snap a photo'],
  ['Check', 'Fix any word the machine got wrong'],
  ['Confirm', 'Nothing is final until you say so'],
  ['Receipt', 'Download a PNG to share'],
]

function Brand() {
  return (
    <button onClick={() => navigate('/')} className="flex items-center gap-3 text-left">
      <Logo />
      <span>
        <span className="block text-[15px] font-semibold leading-tight text-slate-900">SmartOrder AI</span>
        <span className="block text-xs text-slate-400">Kiryana orders, made neat</span>
      </span>
    </button>
  )
}

export default function App() {
  const route = useHashRoute()

  return (
    <div className="min-h-screen lg:pl-64">
      {/* Sidebar (desktop) */}
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-slate-200/80 bg-white px-4 py-5 lg:flex">
        <div className="px-2">
          <Brand />
        </div>
        <nav className="mt-8 space-y-1" aria-label="Main">
          {NAV.map((n) => {
            const on = n.active(route)
            return (
              <button
                key={n.path}
                onClick={() => navigate(n.path)}
                aria-current={on ? 'page' : undefined}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition ${
                  on ? 'bg-brand-50 text-brand-800' : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'
                }`}
              >
                <Icon name={n.icon} className="h-[18px] w-[18px]" />
                {n.label}
              </button>
            )
          })}
        </nav>

        <div className="mt-8 px-3">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">How it works</p>
          <ol className="mt-3 space-y-3">
            {HOW.map(([title, sub], i) => (
              <li key={title} className="flex gap-3">
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-slate-100 text-[10px] font-semibold text-slate-500">
                  {i + 1}
                </span>
                <span className="text-xs leading-snug">
                  <span className="block font-medium text-slate-700">{title}</span>
                  <span className="text-slate-400">{sub}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>

        <div className="mt-auto flex gap-2.5 rounded-xl bg-slate-50 p-3 text-xs text-slate-500">
          <Icon name="shield" className="h-4 w-4 shrink-0 text-brand-600" />
          <p>All AI runs on this computer. Voice notes and photos never go online.</p>
        </div>
      </aside>

      {/* Top bar (phones and tablets) */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur lg:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <Brand />
          <nav className="flex gap-1" aria-label="Main">
            {NAV.map((n) => (
              <button
                key={n.path}
                onClick={() => navigate(n.path)}
                aria-label={n.label}
                aria-current={n.active(route) ? 'page' : undefined}
                className={`flex h-9 w-9 items-center justify-center rounded-xl ${
                  n.active(route) ? 'bg-brand-50 text-brand-700' : 'text-slate-500 hover:bg-slate-100'
                }`}
              >
                <Icon name={n.icon} className="h-5 w-5" />
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8 lg:px-10">
        <div key={JSON.stringify(route)} className="fade-in">
          {route.name === 'home' && <OrderInputPage />}
          {route.name === 'orders' && <OrdersPage />}
          {route.name === 'review' && <DraftEditorPage key={route.draftId} draftId={route.draftId} />}
          {route.name === 'receipt' && <ReceiptPage key={route.draftId} draftId={route.draftId} />}
          {route.name === 'check' && <TranscriptCheckPage key={route.requestId} requestId={route.requestId} />}
        </div>
      </main>
    </div>
  )
}
