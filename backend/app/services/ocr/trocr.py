"""Local handwriting OCR with TrOCR (Microsoft's Transformer OCR), run with ONNX Runtime.

How it works:
  1. RapidOCR's *detector* finds where text is on the page (boxes).
  2. Boxes on the same row are merged into one line image.
  3. TrOCR, a vision-transformer encoder + text decoder trained on handwriting,
     reads each line image.

We use the int8-quantized ONNX export (about 60 MB, no PyTorch needed), so it runs
on a laptop CPU in 1-2 seconds per photo. The model downloads once from Hugging Face.

This is also the model to FINE-TUNE on your own labelled photos later
(see docs/ocr-fine-tuning.md): the same architecture, trained on your handwriting.
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.services.ocr.base import OCRError, OCRLine, OCRResult
from app.services.ocr.images import ink_only, load_image, rotate

DEFAULT_REPO = "Xenova/trocr-small-handwritten"
FILES = ["config.json", "tokenizer.json", "onnx/encoder_model_quantized.onnx", "onnx/decoder_model_quantized.onnx"]


@lru_cache
def _load(repo_or_dir: str):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    folder = Path(repo_or_dir)
    if not folder.is_dir():
        from huggingface_hub import snapshot_download

        try:
            folder = Path(snapshot_download(repo_or_dir, allow_patterns=FILES))
        except Exception as exc:  # noqa: BLE001
            raise OCRError("OCR_MODEL_UNAVAILABLE",
                           "The handwriting model could not be downloaded. The first run needs internet.") from exc
    cfg = json.loads((folder / "config.json").read_text())
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    enc = ort.InferenceSession(str(folder / "onnx/encoder_model_quantized.onnx"), opts)
    dec = ort.InferenceSession(str(folder / "onnx/decoder_model_quantized.onnx"), opts)
    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    return enc, dec, tok, cfg


@lru_cache
def _detector():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def find_line_images(rgb: np.ndarray) -> list[np.ndarray]:
    """Detect text boxes and cut the page into one image per written line."""
    boxes, _ = _detector()(rgb, use_rec=False, use_cls=False)
    items = []
    for b in boxes or []:
        pts = np.array(b[0] if len(b) != 4 else b, dtype=float)
        items.append((pts[:, 1].min(), pts[:, 1].max(), pts[:, 0].min(), pts[:, 0].max()))
    items.sort(key=lambda i: (i[0] + i[1]) / 2)

    rows: list[list] = []
    for it in items:
        if rows:
            top = min(r[0] for r in rows[-1])
            bottom = max(r[1] for r in rows[-1])
            overlap = min(bottom, it[1]) - max(top, it[0])
            if overlap > 0.5 * min(bottom - top, it[1] - it[0]):
                rows[-1].append(it)
                continue
        rows.append([it])

    crops = []
    for r in rows:
        y0, y1 = int(min(i[0] for i in r)), int(max(i[1] for i in r))
        x0, x1 = int(min(i[2] for i in r)), int(max(i[3] for i in r))
        if x1 - x0 < 40 or y1 - y0 < 15:
            continue
        pad = 8
        crops.append(rgb[max(0, y0 - pad): y1 + pad, max(0, x0 - pad): x1 + pad])
    return crops


def page_lines(rgb: np.ndarray) -> tuple[list[np.ndarray], int]:
    """Clean the photo (ink only), find the right way up, return (line crops, rotation).

    Used by the app AND by scripts/make_line_crops.py, so training pictures look
    exactly like the pictures the model sees in the app.
    """
    best: tuple[float, list[np.ndarray], int] | None = None
    for degrees in (0, 90, 270):
        crops = find_line_images(ink_only(rotate(rgb, degrees)))
        # The right orientation has wide, flat lines.
        flatness = sum(c.shape[1] / max(1, c.shape[0]) for c in crops)
        if best is None or flatness > best[0]:
            best = (flatness, crops, degrees)
        if degrees == 0 and crops and flatness / len(crops) > 4:
            break
    return (best[1], best[2]) if best else ([], 0)


class TrOCRProvider:
    name = "trocr"

    def __init__(self, model: str = DEFAULT_REPO, max_tokens: int = 48) -> None:
        self.model = model
        self.max_tokens = max_tokens

    def _read_line(self, crop: np.ndarray) -> tuple[str, float]:
        from PIL import Image

        enc, dec, tok, cfg = _load(self.model)
        im = Image.fromarray(crop).convert("RGB").resize((384, 384), Image.BICUBIC)
        x = ((np.asarray(im, dtype=np.float32) / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)[None]
        hidden = enc.run(None, {"pixel_values": x})[0]
        start = cfg.get("decoder_start_token_id", 2)
        eos = cfg.get("eos_token_id", 2)
        ids, probs = [start], []
        for _ in range(self.max_tokens):  # greedy decoding: take the likeliest next token
            logits = dec.run(None, {"input_ids": np.array([ids], dtype=np.int64),
                                    "encoder_hidden_states": hidden})[0][0, -1]
            p = np.exp(logits - logits.max())
            p /= p.sum()
            nxt = int(p.argmax())
            if nxt == eos:
                break
            ids.append(nxt)
            probs.append(float(p[nxt]))
        text = tok.decode(ids[1:], skip_special_tokens=True).strip()
        return text, (float(np.mean(probs)) if probs else 0.0)

    def read(self, image_bytes: bytes) -> OCRResult:
        crops, degrees = page_lines(load_image(image_bytes))
        if not crops:
            raise OCRError("NO_TEXT_FOUND", "No writing could be read in this photo.")
        lines = []
        for crop in crops:
            text, conf = self._read_line(crop)
            text = text.strip(" .,#'")
            if text:
                lines.append(OCRLine(text=text, confidence=round(conf, 3)))
        if not lines:
            raise OCRError("NO_TEXT_FOUND", "No writing could be read in this photo.")
        return OCRResult(
            text="\n".join(line.text for line in lines),
            lines=lines,
            confidence=round(sum(line.confidence or 0 for line in lines) / len(lines), 3),
            provider=self.name,
            model=f"{self.model} (int8 ONNX)",
            metadata={"rotation": degrees, "line_count": len(lines)},
        )
