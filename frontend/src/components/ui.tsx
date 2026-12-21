import type { ReactNode } from 'react'
import { Icon } from './Icon'
import { INPUT_ICON } from './status'

/** Page title block used at the top of every screen. */
export function PageHeader({ eyebrow, title, children, actions }: { eyebrow?: ReactNode; title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {eyebrow && <div className="mb-1 text-xs font-medium text-slate-400">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[26px]">{title}</h1>
        {children && <p className="mt-1 max-w-2xl text-sm text-slate-500">{children}</p>}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </div>
  )
}

/** The order journey: Input -> Check text -> Review -> Receipt. */
const STEPS = ['Input', 'Check text', 'Review', 'Receipt'] as const
export type Step = (typeof STEPS)[number]

export function Stepper({ current, skipText = false }: { current: Step; skipText?: boolean }) {
  const steps = STEPS.filter((s) => !(skipText && s === 'Check text'))
  const at = steps.indexOf(current)
  return (
    <ol aria-label="Order steps" className="flex items-center gap-1.5 text-xs font-medium sm:gap-2">
      {steps.map((s, i) => {
        const done = i < at
        const active = i === at
        return (
          <li key={s} className="flex items-center gap-1.5 sm:gap-2" aria-current={active ? 'step' : undefined}>
            <span
              className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] ${
                done ? 'bg-brand-600 text-white' : active ? 'bg-brand-100 text-brand-800 ring-1 ring-brand-300' : 'bg-slate-100 text-slate-400'
              }`}
            >
              {done ? <Icon name="check" className="h-3 w-3" strokeWidth={3} /> : i + 1}
            </span>
            <span className={active ? 'text-slate-800' : done ? 'text-slate-500' : 'hidden text-slate-400 sm:inline'}>{s}</span>
            {i < steps.length - 1 && <span className="h-px w-4 bg-slate-200 sm:w-6" />}
          </li>
        )
      })}
    </ol>
  )
}

export function InputBadge({ type, size = 'md' }: { type: string; size?: 'sm' | 'md' }) {
  const i = INPUT_ICON[type] ?? INPUT_ICON.text
  return (
    <span className={`flex shrink-0 items-center justify-center rounded-xl ${i.cls} ${size === 'sm' ? 'h-8 w-8' : 'h-10 w-10'}`} title={i.label}>
      <Icon name={i.icon} className={size === 'sm' ? 'h-4 w-4' : 'h-5 w-5'} />
    </span>
  )
}

export function Spinner({ className = 'h-4 w-4' }: { className?: string }) {
  return <span className={`inline-block animate-spin rounded-full border-2 border-current border-r-transparent ${className}`} aria-hidden />
}

export function Loading({ text = 'Loading…' }: { text?: string }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-slate-500">
      <Spinner /> {text}
    </div>
  )
}
