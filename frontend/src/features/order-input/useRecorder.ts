import { useEffect, useRef, useState } from 'react'

// Records from the microphone with the browser's MediaRecorder (no extra library).
// The result is a small compressed audio file (webm/opus or mp4), which the
// backend's Whisper model can read directly.
export function useRecorder(maxSeconds = 180) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [blob, setBlob] = useState<Blob | null>(null)
  const [error, setError] = useState<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef<number | null>(null)

  useEffect(() => () => stopTracks(), [])

  function stopTracks() {
    if (timer.current) window.clearInterval(timer.current)
    recorder.current?.stream.getTracks().forEach((t) => t.stop())
  }

  async function start() {
    setError(null)
    setBlob(null)
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('This browser cannot record audio. Upload a voice note file instead.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find((m) => MediaRecorder.isTypeSupported(m))
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
      const chunks: Blob[] = []
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
      rec.onstop = () => {
        setBlob(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }))
        setRecording(false)
        stopTracks()
      }
      recorder.current = rec
      rec.start()
      setRecording(true)
      setSeconds(0)
      const started = Date.now()
      timer.current = window.setInterval(() => {
        const s = Math.floor((Date.now() - started) / 1000)
        setSeconds(s)
        if (s >= maxSeconds) rec.stop()
      }, 250)
    } catch {
      setError('Microphone permission was denied. Allow it in the browser, or upload a file instead.')
    }
  }

  function stop() {
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }

  return { recording, seconds, blob, error, start, stop, clear: () => setBlob(null) }
}
