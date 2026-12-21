"""Our own Urdu handwriting reader: a small CRNN trained in this project (runs on CPU).

CRNN = Convolutional Recurrent Neural Network:
  * a CNN looks at the line picture and makes one feature vector per thin vertical slice,
  * a bidirectional LSTM reads those slices left-to-right and right-to-left,
  * a final layer gives, for every slice, a probability for each character (or "blank").
It is trained with CTC loss, which lets the model learn without anyone marking where each
letter is. To read, we take the likeliest character per slice, drop repeats and blanks
("greedy CTC decoding").

Urdu is written right-to-left but the model reads slices left-to-right, so it outputs
the characters in *visual* order. `visual_to_logical` flips that back (numbers like 250
stay as they are, because numbers are written left-to-right even inside Urdu).

The model (about 8 MB, ONNX) is trained with backend/scripts/handwriting/ and loaded from
the folder in URDU_OCR_MODEL. See docs/handwriting-model.md.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from app.services.ocr.base import OCRError, OCRLine, OCRResult
from app.services.ocr.images import load_image
from app.services.ocr.lines import best_angle, find_lines, ink_mask, rotate

_LTR_RUN = re.compile(r"[0-9A-Za-z.]+")
_URDU = re.compile(r"[\u0600-\u06FF]")


def visual_to_logical(text: str) -> str:
    """Flip a right-to-left line between visual and reading order (its own inverse).

    Runs of digits/Latin letters keep their inner order: '250' stays '250'.
    """
    if not _URDU.search(text):
        return text
    parts: list[str] = []
    i = 0
    for m in _LTR_RUN.finditer(text):
        parts.extend(text[i:m.start()])
        parts.append(m.group())
        i = m.end()
    parts.extend(text[i:])
    return "".join(reversed(parts))


def prepare(line: np.ndarray, height: int) -> np.ndarray:
    """White-background line picture -> float32 (1, 1, height, width), ink = 1."""
    ink = 255 - line
    ys, xs = np.where(ink > 64)
    if len(xs):
        ink = ink[max(0, ys.min() - 2): ys.max() + 3, max(0, xs.min() - 2): xs.max() + 3]
    h, w = ink.shape
    width = min(1600, max(16, round(w * height / h)))
    ink = cv2.resize(ink, (width, height), interpolation=cv2.INTER_AREA)
    ink = np.pad(ink, ((0, 0), (0, -width % 4)))  # the model's width step is 4 pixels
    return (ink.astype(np.float32) / 255.0)[None, None]


def ctc_greedy(probs: np.ndarray, charset: str) -> tuple[str, float]:
    """probs: (T, classes) softmax. Class 0 is blank. Returns (logical text, confidence)."""
    best = probs.argmax(1)
    chars, scores, prev = [], [], 0
    for t, k in enumerate(best):
        if k != 0:
            scores.append(float(probs[t, k]))
            if k != prev:
                chars.append(charset[k - 1])
        prev = k
    text = " ".join(visual_to_logical("".join(chars)).split())
    return text, (float(np.mean(scores)) if scores else 0.0)


@lru_cache
def _load(folder: str):
    import onnxruntime as ort

    path = Path(folder)
    model, meta = path / "model.onnx", path / "charset.json"
    if not model.exists() or not meta.exists():
        raise OCRError("OCR_MODEL_UNAVAILABLE",
                       f"The Urdu handwriting model was not found in '{folder}'. "
                       "Set URDU_OCR_MODEL to the folder with model.onnx and charset.json.")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    info = json.loads(meta.read_text(encoding="utf-8"))
    return ort.InferenceSession(str(model), opts), info["charset"], int(info.get("height", 40))


class UrduHandwritingProvider:
    name = "urdu"

    def __init__(self, model_dir: str) -> None:
        self.model_dir = model_dir

    def read_line(self, line: np.ndarray) -> tuple[str, float]:
        session, charset, height = _load(self.model_dir)
        logits = session.run(None, {"image": prepare(line, height)})[0][0]
        p = np.exp(logits - logits.max(1, keepdims=True))
        return ctc_greedy(p / p.sum(1, keepdims=True), charset)

    def read(self, image_bytes: bytes) -> OCRResult:
        _load(self.model_dir)  # fail early with a clear message if the model is missing
        mask = ink_mask(load_image(image_bytes))
        if mask.sum() < 200:
            raise OCRError("NO_TEXT_FOUND", "No writing could be found in this photo.")
        # Photos come sideways or upside down. Read the page all four ways and keep the
        # way the model is most sure about (upside-down Urdu gives low-confidence nonsense).
        best = None
        for base in (0, 90, 180, 270):
            angle = best_angle(mask, base)
            crops = find_lines(rotate(mask, angle))
            read = [self.read_line(c.image) for c in crops]
            # short, unsure readings are page edges, margin marks or dots: not order lines
            read = [(t, c) for t, c in read if t.strip(" .،-") and (c >= 0.8 or len(t) > 4)]
            chars = sum(len(t) for t, _ in read)
            score = sum(c * len(t) for t, c in read) / chars if chars else 0.0
            if best is None or score > best[0]:
                best = (score, read, angle)
        score, read, angle = best
        if not read:
            raise OCRError("NO_TEXT_FOUND", "No writing could be read in this photo.")
        lines = [OCRLine(text=t, confidence=round(c, 3)) for t, c in read]
        return OCRResult(
            text="\n".join(line.text for line in lines),
            lines=lines,
            confidence=round(score, 3),
            provider=self.name,
            model=f"SmartOrder Urdu CRNN ({Path(self.model_dir).name})",
            metadata={"rotation": round(angle % 360, 1), "line_count": len(lines)},
        )
