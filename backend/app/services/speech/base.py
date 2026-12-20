"""Speech-to-text providers share this small interface, so the model can be swapped."""

from dataclasses import dataclass, field
from typing import Protocol


class SpeechError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class SpeechResult:
    text: str
    language: str | None
    duration_seconds: float
    confidence: float | None  # average word probability (0-1); a score, not calibrated
    provider: str
    model: str
    segments: list[dict] = field(default_factory=list)


class SpeechProvider(Protocol):
    name: str

    def transcribe(self, audio_path: str, language: str | None = None) -> SpeechResult: ...
