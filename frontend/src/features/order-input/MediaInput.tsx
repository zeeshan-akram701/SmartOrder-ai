import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { api } from '../../services/api'
import { useRecorder } from './useRecorder'

const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

function useObjectUrl(blob: Blob | null) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    if (!blob) return setUrl(null)
    const u = URL.createObjectURL(blob)
    setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [blob])
  return url
}

function useSubmit() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  async function send(kind: 'voice' | 'image', file: Blob, name: string, lang?: string) {
    setBusy(true)
    setError(null)
    try {
      const res = await api.uploadOrder(kind, file, name, lang)
      navigate(`/requests/${res.request.id}`)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, send }
}

export function VoiceInput() {
  const rec = useRecorder()
  const [file, setFile] = useState<File | null>(null)
  const [lang, setLang] = useState('')
  const audio = file ?? rec.blob
  const url = useObjectUrl(audio)
  const { busy, error, send } = useSubmit()

  return (
    <div className="mt-4 space-y-4">
      <p className="text-sm text-stone-500">
        Record the order, or upload a WhatsApp voice note. It is turned into text on this computer (nothing
        goes to the internet). You check the text next.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        {!rec.recording ? (
          <button
            onClick={() => {
              setFile(null)
              rec.start()
            }}
            className="flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 font-medium text-white shadow-sm hover:bg-red-700"
          >
            <span className="h-2.5 w-2.5 rounded-full bg-white" /> Record
          </button>
        ) : (
          <button
            onClick={rec.stop}
            className="flex items-center gap-2 rounded-xl bg-stone-900 px-4 py-2.5 font-medium text-white"
          >
            <span className="h-2.5 w-2.5 animate-pulse rounded-sm bg-red-500" /> Stop · {fmt(rec.seconds)}
          </button>
        )}
        <span className="text-sm text-stone-400">or</span>
        <label className="cursor-pointer rounded-xl border border-stone-300 bg-white px-4 py-2.5 text-sm font-medium text-stone-700 hover:bg-stone-50">
          Upload voice note
          <input
            type="file"
            accept="audio/*,.opus,.ogg,.m4a,.mp3,.wav,.webm"
            className="sr-only"
            onChange={(e) => {
              rec.clear()
              setFile(e.target.files?.[0] ?? null)
            }}
          />
        </label>
        <label className="ml-auto flex items-center gap-2 text-sm text-stone-600">
          Language
          <select value={lang} onChange={(e) => setLang(e.target.value)} className="rounded-lg border border-stone-300 bg-white px-2 py-1.5">
            <option value="">Auto</option>
            <option value="ur">Urdu</option>
            <option value="en">English</option>
          </select>
        </label>
      </div>
      {rec.error && <p className="text-sm text-red-700">{rec.error}</p>}
      {url && (
        <div className="space-y-3 rounded-xl border border-stone-200 bg-stone-50 p-3">
          <audio controls src={url} className="w-full" />
          <button
            disabled={busy}
            onClick={() => audio && send('voice', audio, file?.name ?? `recording.${audio.type.includes('mp4') ? 'm4a' : 'webm'}`, lang)}
            className="rounded-xl bg-brand-700 px-5 py-2.5 font-medium text-white shadow-sm hover:bg-brand-800 disabled:opacity-50"
          >
            {busy ? 'Listening… (this can take a few seconds)' : 'Turn voice into text'}
          </button>
        </div>
      )}
      {error ? <ErrorBanner error={error} /> : null}
    </div>
  )
}

export function PhotoInput() {
  const [file, setFile] = useState<File | null>(null)
  const url = useObjectUrl(file)
  const { busy, error, send } = useSubmit()

  return (
    <div className="mt-4 space-y-4">
      <p className="text-sm text-stone-500">
        Take or upload a photo of a handwritten or printed order list. Text is read on this computer. Handwriting
        is hard for machines, so you will check and fix the text next.
      </p>
      <label className="flex cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-stone-300 bg-stone-50 p-6 text-center hover:border-brand-500">
        <span className="font-medium text-stone-700">{file ? 'Choose another photo' : 'Choose or take a photo'}</span>
        <span className="text-xs text-stone-500">JPG, PNG or WEBP · up to 15 MB</span>
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          className="sr-only"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
      {url && (
        <div className="space-y-3">
          <img src={url} alt="Order photo preview" className="max-h-80 rounded-xl border border-stone-200 object-contain" />
          <button
            disabled={busy}
            onClick={() => file && send('image', file, file.name)}
            className="rounded-xl bg-brand-700 px-5 py-2.5 font-medium text-white shadow-sm hover:bg-brand-800 disabled:opacity-50"
          >
            {busy ? 'Reading the photo…' : 'Read the photo'}
          </button>
        </div>
      )}
      {error ? <ErrorBanner error={error} /> : null}
    </div>
  )
}
