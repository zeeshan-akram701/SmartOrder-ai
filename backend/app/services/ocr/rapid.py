"""Local OCR with RapidOCR (PaddleOCR's models running on ONNX Runtime).

Why RapidOCR: it installs with pip only (no extra program to install on Windows),
runs on CPU in about a second per photo, and in our test on real order photos it
read handwriting far better than Tesseract. It does NOT read Urdu script.

To cope with phone photos we try a few versions of the image (as-is, ink-only,
and turned 90 degrees either way) and keep the reading with the most confident text.
"""

import re
from functools import lru_cache

import numpy as np

from app.services.ocr.base import OCRError, OCRLine, OCRResult
from app.services.ocr.images import ink_only, load_image, rotate


@lru_cache
def _engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


# Characters that can really appear in an order (Latin, Urdu/Arabic, digits, basic marks).
_ALLOWED = re.compile(r"[^A-Za-z0-9\u0600-\u06ff\s.,/()\-:·•α]")
_LETTERS = re.compile(r"[A-Za-z0-9\u0600-\u06ff]")


def _clean_box_text(text: str) -> str:
    return re.sub(r"\s+", " ", _ALLOWED.sub("", text)).strip(" .-+:")


def _group_lines(boxes: list, min_score: float = 0.5) -> list[OCRLine]:
    """RapidOCR returns word boxes. Put boxes on the same row together, top to bottom.
    Boxes that are mostly dots/lines from the notebook paper are dropped."""
    items = []
    for box, text, score in boxes:
        text = _clean_box_text(text)
        if float(score) < min_score or len(_LETTERS.findall(text)) < 2:
            continue
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append((min(ys), max(ys), min(xs), text, float(score)))
    items.sort(key=lambda i: (i[0] + i[1]) / 2)

    rows: list[list] = []
    for item in items:
        mid = (item[0] + item[1]) / 2
        if rows:
            top = min(r[0] for r in rows[-1])
            bottom = max(r[1] for r in rows[-1])
            if top <= mid <= bottom:
                rows[-1].append(item)
                continue
        rows.append([item])

    lines = []
    for row in rows:
        row.sort(key=lambda i: i[2])
        text = " ".join(i[3].strip() for i in row if i[3].strip())
        if text:
            score = sum(i[4] for i in row) / len(row)
            lines.append(OCRLine(text=text, confidence=round(score, 3)))
    return lines


def _quality(lines: list[OCRLine]) -> float:
    """More confident letters = better reading. Squaring the score punishes junk."""
    return sum(len(_LETTERS.findall(line.text)) * (line.confidence or 0) ** 2 for line in lines)


class RapidOCRProvider:
    name = "rapidocr"

    def __init__(self, min_score: float = 0.5) -> None:
        self.min_score = min_score

    def _run(self, image: np.ndarray) -> list[OCRLine]:
        result, _ = _engine()(image, use_angle_cls=True, text_score=0.3)
        return _group_lines(result or [], self.min_score)

    def read(self, image_bytes: bytes) -> OCRResult:
        rgb = load_image(image_bytes)
        tried = []
        best: tuple[float, list[OCRLine], str] | None = None
        for degrees in (0, 90, 270):
            base = rotate(rgb, degrees)
            for variant, image in (("ink", ink_only(base)), ("original", base)):
                lines = self._run(image)
                q = _quality(lines)
                if variant == "original":
                    q *= 0.75  # ink-only keeps word gaps better; prefer it unless clearly worse
                tried.append({"rotation": degrees, "variant": variant, "quality": round(q, 1)})
                if best is None or q > best[0]:
                    best = (q, lines, f"{variant}@{degrees}")
            # A clear upright reading needs no rotation tries.
            if degrees == 0 and best and best[0] > 25:
                break
        if best is None or not best[1]:
            raise OCRError("NO_TEXT_FOUND", "No writing could be read in this photo.")
        lines = best[1]
        conf = sum(line.confidence or 0 for line in lines) / len(lines)
        return OCRResult(
            text="\n".join(line.text for line in lines),
            lines=lines,
            confidence=round(conf, 3),
            provider=self.name,
            model="PP-OCR (rapidocr-onnxruntime)",
            metadata={"picked": best[2], "tried": tried},
        )
