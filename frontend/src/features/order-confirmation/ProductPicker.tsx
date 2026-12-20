import { useEffect, useRef, useState } from 'react'
import { api } from '../../services/api'
import type { Candidate, Product } from '../../types/api'

interface Props {
  value: Product | null
  candidates: Candidate[]
  catalogue: Product[]
  onChange: (p: Product) => void
}

export function ProductPicker({ value, candidates, catalogue, onChange }: Props) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Product[]>(catalogue)
  const box = useRef<HTMLDivElement>(null)

  // Search the server (it also knows aliases like "cheeni" or "چینی").
  useEffect(() => {
    if (!open) return
    if (!query.trim()) {
      setResults(catalogue)
      return
    }
    const t = setTimeout(() => {
      api.products(query).then(setResults).catch(() => setResults([]))
    }, 200)
    return () => clearTimeout(t)
  }, [query, open, catalogue])

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])

  const byId = new Map(catalogue.map((p) => [p.id, p]))
  const suggestions = candidates.map((c) => byId.get(c.product_id)).filter(Boolean) as Product[]

  function pick(p: Product) {
    onChange(p)
    setOpen(false)
    setQuery('')
  }

  return (
    <div className="relative" ref={box}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className={`flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm ${
          value
            ? 'border-stone-300 bg-white hover:border-stone-400'
            : 'border-amber-400 bg-amber-50 text-amber-800 hover:border-amber-500'
        }`}
      >
        {value ? (
          <span className="min-w-0">
            <span className="block truncate font-medium text-stone-900">{value.name}</span>
            {value.name_urdu && <span className="urdu block truncate text-xs text-stone-500" style={{ lineHeight: 1.9 }}>{value.name_urdu}</span>}
          </span>
        ) : (
          <span className="font-medium">Choose product…</span>
        )}
        <span aria-hidden className="text-stone-400">▾</span>
      </button>

      {open && (
        <div className="absolute z-20 mt-1 w-full min-w-72 rounded-xl border border-stone-200 bg-white p-2 shadow-xl">
          <input
            autoFocus
            dir="auto"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search: cheeni, چینی, sugar…"
            className="w-full rounded-lg border border-stone-200 px-3 py-2 text-sm outline-none focus:border-brand-600"
          />
          <ul role="listbox" className="mt-2 max-h-72 overflow-auto text-sm">
            {!query && suggestions.length > 0 && (
              <>
                <li className="px-2 pb-1 pt-1 text-[11px] font-semibold uppercase tracking-wide text-stone-400">
                  Suggested
                </li>
                {suggestions.map((p) => (
                  <Option key={'s' + p.id} p={p} selected={value?.id === p.id} onPick={pick} highlight />
                ))}
                <li className="px-2 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-stone-400">
                  All products
                </li>
              </>
            )}
            {results.map((p) => (
              <Option key={p.id} p={p} selected={value?.id === p.id} onPick={pick} />
            ))}
            {results.length === 0 && <li className="px-2 py-3 text-stone-500">No product found.</li>}
          </ul>
        </div>
      )}
    </div>
  )
}

function Option({ p, selected, onPick, highlight }: { p: Product; selected: boolean; onPick: (p: Product) => void; highlight?: boolean }) {
  return (
    <li role="option" aria-selected={selected}>
      <button
        type="button"
        onClick={() => onPick(p)}
        className={`flex w-full items-center justify-between gap-3 rounded-lg px-2 py-1.5 text-left hover:bg-stone-100 ${
          selected ? 'bg-brand-50' : highlight ? 'bg-amber-50/60' : ''
        }`}
      >
        <span className="truncate">{p.name}</span>
        {p.name_urdu && <span className="urdu shrink-0 text-xs text-stone-500" style={{ lineHeight: 1.9 }}>{p.name_urdu}</span>}
      </button>
    </li>
  )
}
