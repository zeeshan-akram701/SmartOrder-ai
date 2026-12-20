# 0004: Voice and photo reading run only on the laptop (no cloud AI)

Date: 2026-12-20 · Status: accepted (owner's decision)

This is a deep-learning project, so the models must run locally and be trainable by the
owner. No cloud or online AI API (no Claude/OpenAI/Google vision or speech APIs) is used.

- **Voice:** Faster-Whisper `small`, int8, CPU (~480 MB, downloaded once). It only picks
  between Urdu and English (Hindi-like guesses count as Urdu, so no Devanagari output).
  A short prompt with kiryana words helps spelling.
- **Photos:** RapidOCR (PaddleOCR models in ONNX, ship with the pip package) is the default.
  Tesseract was tried first and read handwriting as garbage. TrOCR small (int8 ONNX, ~60 MB)
  is the option to fine-tune (see `docs/ocr-fine-tuning.md`).
- **Spelling repair** after OCR uses our own catalogue and unit words (no model).
- All providers sit behind small interfaces (`services/speech/base.py`, `services/ocr/base.py`),
  so a better local model can be swapped in by changing `.env`.

The only internet use is the one-time model download.
