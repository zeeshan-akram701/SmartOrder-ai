import { ApiError } from '../services/api'
import { Icon } from './Icon'

export function ErrorBanner({ error }: { error: unknown }) {
  if (!error) return null
  const message = error instanceof Error ? error.message : 'Something went wrong.'
  const details = error instanceof ApiError ? error.details : []
  return (
    <div role="alert" className="fade-in flex gap-3 rounded-xl border border-rose-200 bg-rose-50/70 px-4 py-3 text-sm text-rose-800">
      <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        <p className="font-medium">{message}</p>
        {details.length > 0 && (
          <ul className="mt-1 list-disc pl-5 text-rose-700">
            {details.slice(0, 5).map((d, i) => (
              <li key={i}>
                {d.field}: {d.reason.replaceAll('_', ' ')}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
