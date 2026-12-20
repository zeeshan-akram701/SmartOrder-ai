import { ApiError } from '../services/api'

export function ErrorBanner({ error }: { error: unknown }) {
  if (!error) return null
  const message = error instanceof Error ? error.message : 'Something went wrong.'
  const details = error instanceof ApiError ? error.details : []
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      <p className="font-medium">{message}</p>
      {details.length > 0 && (
        <ul className="mt-1 list-disc pl-5 text-red-700">
          {details.slice(0, 5).map((d, i) => (
            <li key={i}>
              {d.field}: {d.reason.replaceAll('_', ' ')}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
