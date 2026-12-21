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

## Urdu handwriting model

Measured 2026-12-21 on **7 photos the model never saw** (held out by page; ground truth in
`datasets/evaluation/handwriting/cases.json`, photos private). 16 order lines on those pages are
products from the demo catalogue; the rest (dry fruits, shampoo, toothpaste) count only in CER.
See [handwriting-model.md](handwriting-model.md) for how the model was built.

```powershell
python scripts/evaluate.py images --ocr urdu --cases ..\datasets\evaluation\handwriting\cases.json --images ..\datasets\raw\handwriting\test_photos
```

**Whole pages, through the real pipeline** (photo → lines → text → spelling repair → parser → catalogue):

| Engine | Order lines right (of 16) | Product found | Page CER |
| --- | --- | --- | --- |
| RapidOCR (old default) | 0 | 0% | 0.98 |
| TrOCR small (not fine-tuned) | 0 | 0% | 1.00 |
| **Urdu CRNN, raw text** | 10 | 94% | 0.08 |
| **Urdu CRNN + Urdu spelling repair** | **13** | **94%** | **0.06** |
| (perfect text typed by hand: the ceiling) | 15 | 94% | 0.00 |

"Order line right" = product, quantity **and** unit all right. The perfect-text ceiling is 15, not
16, because the parser does not match `کپڑے دھونے والا صابن` to the catalogue's `کپڑے دھونے کا صابن`.

**Each step on the 30 held-out lines** (character error rate of one line, lower is better):

| Model | Line CER |
| --- | --- |
| before training | 0.98 |
| after stage A (synthetic lines only, 5,000 steps) | 0.21 |
| **after stage B (fine-tuned on 104 of your lines, best on validation)** | **0.09** |

Other results:

- **Line finder**: found ~190 lines on the 35 photos; RapidOCR's detector found 40.
- **Which way is up**: right on 35 of 35 photos (about two thirds were taken sideways).
- **Speed**: about 1-3 s per photo on 4 CPU cores (it reads the page 4 ways to find which is up).

Remaining mistakes on the test pages: a few letters in rare words (`ادام` for `بادام`,
`کشش` for `کشمش`), `چاول 150 کلو` for `10 کلو`, `آٹا کا سامان` for `آج کا سامان`, and
`چار` read as `دار`. The check screen is where these get fixed. One writer, 104 training lines,
7 test pages: more photos (and other writers) will move these numbers the most.
