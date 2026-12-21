# 0006: Our own Urdu handwriting model (CRNN), not fine-tuned TrOCR

Date: 2026-12-21. Status: accepted.

## Context

The owner wrote 35 photos of Urdu handwritten orders for training. RapidOCR and TrOCR read 0
of them. The owner's rules: everything local, CPU only, a deep-learning project.

## Decision

- Add a handwriting line finder (`app/services/ocr/lines.py`, image maths, no model).
- Add a small CRNN + CTC line reader (`app/services/ocr/urdu.py`, 2 M parameters, ONNX),
  selected with `OCR_PROVIDER=urdu`. RapidOCR stays the default; TrOCR stays available.
- Train it in two stages: 120,000 synthetic font-rendered lines, then fine-tune on the
  owner's labelled lines (kit in `backend/scripts/handwriting/`).
- Add Urdu spelling repair (one-letter fixes, split glued words) using catalogue, unit,
  number words and `app/data/urdu_words.txt`.

## Why not TrOCR

TrOCR small (62 M parameters) starts with no Urdu, and fine-tuning it on ~150 lines on a
laptop CPU is too slow and too little data. A CRNN is the standard light model for one-line
text recognition, trains on CPU in about 2 hours, and is an 8 MB file.

## Consequences

- Model weights are not in git (`models/` is ignored; they come from the owner's private
  photos). They are shared as a file and can be rebuilt with the training kit.
- The model knows one writer. New writers need new labelled lines.
