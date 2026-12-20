"""Local speech-to-text with Faster-Whisper (OpenAI Whisper, made fast on CPU).

- Model size comes from settings (WHISPER_MODEL_SIZE, default 'small', ~460 MB).
  The model downloads once from Hugging Face, then works offline.
- int8 on CPU keeps memory near 1 GB and speed usable on a normal laptop.
- We give Whisper a short 'initial prompt' with kiryana words (cheeni, tura, peti...)
  so it spells them the way our parser and catalogue expect.
- Voice activity detection (VAD) skips silence, so long pauses don't cost time.
"""

from functools import lru_cache

from app.services.speech.base import SpeechError, SpeechResult

PROMPTS = {
    "ur": "دکان کا آرڈر: دو توڑے چینی، پانچ کلو آٹا، ایک پیٹی تیل، ایک درجن انڈے، دو بوری چاول، گھی، دال۔",
    "en": "Shop order: 2 bags of sugar, 5 kg flour, 1 carton of oil, 1 dozen eggs, tea, biscuits.",
}


# Words we want Whisper to "listen for" (it biases spelling towards these).
HOTWORDS = {
    "ur": "چینی آٹا تیل آئل گھی دال چاول توڑے بوری درجن پیٹی کارٹن کلو پیکٹ ڈبے کوثر سپر",
    "en": "oil sugar flour atta ghee daal rice tura bori dozen peti carton packets boxes kg",
}

# Hindi and Urdu are the same spoken language; Whisper often labels Urdu speech
# as Hindi (and writes Devanagari). Their probabilities are added together.
URDU_LIKE = {"ur", "hi", "pa", "sd", "ne", "mr", "si", "bn", "gu"}


@lru_cache
def _load_model(size: str, device: str, compute_type: str, download_root: str | None):
    from faster_whisper import WhisperModel

    return WhisperModel(size, device=device, compute_type=compute_type, download_root=download_root)


class FasterWhisperProvider:
    name = "faster-whisper"

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        download_root: str | None = None,
        max_seconds: int = 180,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.download_root = download_root or None
        self.max_seconds = max_seconds

    @staticmethod
    def _urdu_or_english(model, audio_path: str) -> str:
        """Pick 'ur' or 'en' only, so the transcript is always in Urdu script or English."""
        from faster_whisper.audio import decode_audio

        audio = decode_audio(audio_path, sampling_rate=16000)[: 16000 * 30]
        _, _, all_probs = model.detect_language(audio)
        probs = dict(all_probs)
        urdu = sum(p for code, p in probs.items() if code in URDU_LIKE)
        return "en" if probs.get("en", 0) > urdu else "ur"

    def transcribe(self, audio_path: str, language: str | None = None) -> SpeechResult:
        try:
            model = _load_model(self.model_size, self.device, self.compute_type, self.download_root)
        except Exception as exc:  # noqa: BLE001
            raise SpeechError(
                "SPEECH_MODEL_UNAVAILABLE",
                "The speech model could not be loaded. The first run needs internet to download it.",
            ) from exc

        try:
            lang = language if language in ("ur", "en") else self._urdu_or_english(model, audio_path)
            segments_iter, info = model.transcribe(
                audio_path,
                language=lang,
                hotwords=HOTWORDS.get(lang),
                task="transcribe",
                beam_size=5,
                vad_filter=True,
                initial_prompt=PROMPTS.get(lang or "ur"),
                condition_on_previous_text=False,
                word_timestamps=True,
            )
            if info.duration > self.max_seconds:
                raise SpeechError(
                    "AUDIO_TOO_LONG", f"Voice notes can be at most {self.max_seconds // 60} minutes."
                )
            segments = list(segments_iter)
        except SpeechError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise SpeechError("AUDIO_UNREADABLE", "This audio file could not be decoded.") from exc

        text = " ".join(s.text.strip() for s in segments).strip()
        if not text:
            raise SpeechError("NO_SPEECH", "No speech was heard in this recording.")
        probs = [w.probability for s in segments for w in (s.words or [])]
        return SpeechResult(
            text=text,
            language=info.language,
            duration_seconds=round(info.duration, 2),
            confidence=round(sum(probs) / len(probs), 3) if probs else None,
            provider=self.name,
            model=f"whisper-{self.model_size} ({self.compute_type})",
            segments=[{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments],
        )
