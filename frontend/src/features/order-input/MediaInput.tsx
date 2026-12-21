import { useEffect, useState } from 'react'
import { navigate } from '../../app/useHashRoute'
import { ErrorBanner } from '../../components/ErrorBanner'
import { Icon } from '../../components/Icon'
import { Spinner } from '../../components/ui'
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
    <div className="mt-5 space-y-4">
      <div className="flex flex-col items-center gap-4 rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 px-4 py-8 text-center">
        {!rec.recording ? (
          <button
            onClick={() => {
              setFile(null)
              rec.start()
            }}
            aria-label="Start recording"
            className="flex h-20 w-20 items-center justify-center rounded-full bg-rose-500 text-white shadow-lg shadow-rose-500/25 ring-8 ring-rose-100 transition hover:scale-105 hover:bg-rose-600"
          >
            <Icon name="mic" className="h-8 w-8" />
          </button>
        ) : (
          <button
            onClick={rec.stop}
            aria-label="Stop recording"
            className="flex h-20 w-20 animate-pulse items-center justify-center rounded-full bg-slate-900 text-white ring-8 ring-rose-100"
          >
            <span className="h-6 w-6 rounded-md bg-rose-500" />
          </button>
        )}
        <div>
          <p className="font-medium text-slate-800">{rec.recording ? `Recording… ${fmt(rec.seconds)}` : 'Tap to record the order'}</p>
          <p className="mt-0.5 text-xs text-slate-400">Turned into text on this computer. You check the text next.</p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2">
          <label className="btn-secondary cursor-pointer py-2">
            <Icon name="upload" className="h-4 w-4" /> Upload voice note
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
          <label className="flex items-center gap-2 text-sm text-slate-500">
            <span>Language</span>
            <select value={lang} onChange={(e) => setLang(e.target.value)} className="field w-auto py-2">
              <option value="">Auto</option>
              <option value="ur">Urdu</option>
              <option value="en">English</option>
            </select>
          </label>
        </div>
      </div>
      {rec.error && <p className="text-sm text-rose-700">{rec.error}</p>}
      {url && (
        <div className="fade-in space-y-3 rounded-2xl border border-slate-200 p-4">
          {file && <p className="truncate text-xs text-slate-500">{file.name}</p>}
          <audio controls src={url} className="w-full" />
          <button
            disabled={busy}
            onClick={() => audio && send('voice', audio, file?.name ?? `recording.${audio.type.includes('mp4') ? 'm4a' : 'webm'}`, lang)}
            className="btn-primary px-5"
          >
            {busy ? <Spinner /> : <Icon name="sparkle" className="h-4 w-4" />}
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
    <div className="mt-5 space-y-4">
      <label className="group flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50/60 px-4 py-8 text-center transition hover:border-sky-300 hover:bg-sky-50/40">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-sky-50 text-sky-600 ring-8 ring-sky-50/60 transition group-hover:scale-105">
          <Icon name="camera" className="h-7 w-7" />
        </span>
        <span>
          <span className="block font-medium text-slate-800">{file ? 'Choose another photo' : 'Choose or take a photo'}</span>
          <span className="mt-0.5 block text-xs text-slate-400">Handwritten or printed list · JPG, PNG or WEBP · up to 15 MB</span>
        </span>
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          className="sr-only"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
      {url && (
        <div className="fade-in flex flex-col gap-4 rounded-2xl border border-slate-200 p-4 sm:flex-row sm:items-end">
          <img src={url} alt="Order photo preview" className="max-h-72 rounded-xl border border-slate-100 bg-slate-50 object-contain" />
          <div className="space-y-2">
            <p className="text-xs text-slate-500">Handwriting is hard for machines, so you will check and fix the text on the next screen.</p>
            <button disabled={busy} onClick={() => file && send('image', file, file.name)} className="btn-primary px-5">
              {busy ? <Spinner /> : <Icon name="sparkle" className="h-4 w-4" />}
              {busy ? 'Reading the photo…' : 'Read the photo'}
            </button>
          </div>
        </div>
      )}
      {error ? <ErrorBanner error={error} /> : null}
    </div>
  )
}
