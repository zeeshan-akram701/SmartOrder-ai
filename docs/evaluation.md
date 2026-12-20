# How well does it read? (measured 2026-12-20)

Run it yourself (from `backend/`):

```powershell
python scripts/evaluate.py voice
python scripts/evaluate.py images --images ..\datasets\raw\images          # RapidOCR (default)
python scripts/evaluate.py images --ocr trocr --images ..\datasets\raw\images
```

Each case goes through the **real** pipeline (speech/OCR → spelling repair → parser →
catalogue matcher → unit rules). Scores:

- **line F1**: an order line counts only if product, quantity **and** unit are all right.
- **product recall**: share of expected products found at all.
- **CER**: character error rate of the text vs. what was really said/written (lower is better).

## Voice (Faster-Whisper small, int8, CPU)

16 synthetic voice orders made with local text-to-speech voices (Pakistani and Indian Urdu,
male/female, fast, noisy, English, code-switching). They are in `datasets/evaluation/voice/`.

| | Result |
| --- | --- |
| Line F1 | **0.80** |
| Product recall | 0.86 |
| Perfect orders | 9 / 16 |
| Mean CER | 0.17 |
| Speed | 3-8 s per clip on a laptop-class CPU (about real time) |

Improvement steps on the same set: first version F1 0.60 → Urdu sound-alike spelling
tolerance 0.73 → parser fixes (filler words, "Please send...", besan vs. bees) **0.80**.

Known misses: brand names heard wrong ("Kausar" → "کارسر"), very fast speech, spoken
corrections ("do kilo, nahi nahi, teen kilo": the system keeps both, you fix it on the check
screen). Real voice notes (phone mic, shop noise) will score lower than synthetic voices.

## Photos (4 real handwritten orders)

| Engine | Line F1 | Product recall | CER |
| --- | --- | --- | --- |
| RapidOCR, raw text | 0.00 | 0.36 | 0.50 |
| RapidOCR + spelling repair (**default**) | **0.34** | 0.46 | 0.45 |
| TrOCR small + spelling repair | 0.25 | 0.50 | 0.49 |

Per photo (default engine): English 2/4 lines, Roman Urdu 4/10, sideways photo 1/3,
**Urdu script 0/5**. No off-the-shelf local model reads this Urdu handwriting. This is why the
app always shows the text for you to fix before making a draft, and why
[ocr-fine-tuning.md](ocr-fine-tuning.md) exists. 4 photos is a very small test set: treat
these numbers as a first baseline.
