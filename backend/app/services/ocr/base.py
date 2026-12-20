"""OCR = reading text from a photo. Every OCR engine is wrapped in a 'provider'
with the same small interface, so we can swap engines without touching the rest."""

from dataclasses import dataclass, field
from typing import Protocol


class OCRError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class OCRLine:
    text: str
    confidence: float | None = None


@dataclass
class OCRResult:
    text: str  # all lines joined with newlines
    lines: list[OCRLine]
    confidence: float | None  # average line score (0-1); a score, not a probability
    provider: str
    model: str | None = None
    metadata: dict = field(default_factory=dict)


class OCRProvider(Protocol):
    name: str

    def read(self, image_bytes: bytes) -> OCRResult: ...
