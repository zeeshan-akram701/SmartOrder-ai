# Our own Urdu handwriting model

SmartOrder can read photos of **Urdu handwritten orders** with a small model trained in this
project, on your own handwriting. Everything runs on your laptop CPU. No cloud AI is used,
not for training and not in the app.

Results on 7 photos the model never saw are in [evaluation.md](evaluation.md#urdu-handwriting-model).

## Why a new model (and not TrOCR)?

We first tried the off-the-shelf readers on 35 of your order photos:

- **RapidOCR** (the default) was trained on printed Chinese/English. Its line finder found only
  40 of about 190 written lines, and it read 0 of 17 order lines on the test pages.
- **TrOCR small** starts with zero Urdu reading skill, is 62 M parameters and needs a GPU to
  train in reasonable time. With ~150 labelled lines it cannot learn a whole new script.

So we built two pieces ourselves:

1. **A line finder for handwriting** (`backend/app/services/ocr/lines.py`, plain image maths, no AI).
2. **A CRNN reader** (`backend/app/services/ocr/urdu.py`, about 2 M parameters, an 8 MB file):
   small enough to train on a laptop CPU, and designed for one-line text recognition.

## How a photo is read

```
photo ─► ink mask ─► straighten ─► cut into lines ─► CRNN reads each line ─► text
          (keep blue/black pen,      (try 0/90/180/270°, keep the way
           drop paper and ruling)     the model is most confident)
```

1. **Ink mask.** Blue pen = pixels that are clearly bluer than red/green and darker than the
   paper around them. If there is almost no blue, black pen is used instead and printed ruled
   lines (long and thin) are removed.
2. **Straighten.** For each base direction (0°, 90°, 180°, 270°) it tries angles ±15° and keeps
   the one where the ink piles up into a few sharp rows.
3. **Cut into lines.** Letter-sized strokes are smeared sideways so the words of one line join;
   pieces at the same height become one line (two columns of a table on the same row = one line);
   every dot and small mark is given to the line it belongs to. Lines that touch are split.
4. **Read.** The CRNN reads every line. Urdu read upside down gives low-confidence nonsense,
   so the direction with the highest confidence wins.
5. The text then goes to the normal check screen, spelling repair, parser and catalogue matcher.
   **You still review and fix the text before any draft is made.**

## The model: CRNN + CTC

- **CNN** (6 convolution layers): turns a line picture, 40 pixels high, into one feature
  vector for every 4-pixel-wide vertical slice.
- **Bidirectional LSTM** (2 layers): reads those slices in both directions, so each slice
  knows its neighbours (Urdu letters change shape depending on neighbours).
- **Output layer**: a probability for each of 50 characters, or "blank", per slice.
- **CTC loss**: we only give the text of each line, never where each letter is; CTC adds up all
  possible alignments. Reading = take the likeliest character per slice, drop repeats and blanks.
- **Right-to-left**: the model reads slices left to right, so labels are flipped into
  "visual order" for training and flipped back when reading. Numbers like `250` keep their order.

## How it was trained (two stages)

**Stage A: synthetic data (teaches the Urdu script and shop words).** 120,000 lines were made by
`make_synthetic.py`: random order lines (products from `catalogue.json` and the 100-product
practice list, units, quantities as digits or words like `پانچ`, `آدھا`, `ڈیڑھ`, short sentences)
drawn with 39 free Urdu/Arabic fonts, then slanted, rotated, wobbled, stretched, made thicker or
thinner and turned into the same black-on-white look as the app's ink mask. Digits are drawn as
Western or Urdu digits at random but always labelled as Western digits.

**Stage B: fine-tuning on your handwriting (teaches your hand).** Your labelled lines were mixed
50/50 with synthetic lines (so the model does not forget the script), and every time a real line
is used it gets a new random slant, rotation, wobble and thickness (augmentation), so 104 lines
act like thousands.

**Honest split.** Your 35 photos are several pages, some photographed twice. They were split
**by page**, so no page is in two sets:

| Set | Photos | Lines | Used for |
| --- | --- | --- | --- |
| train | 25 | 104 | learning |
| validation | 3 | 13 | choosing the best checkpoint |
| test | 7 | 30 | only the final score, never for any choice |

## Use it in the app

1. Get the trained model folder `urdu-handwriting/` (`model.onnx` + `charset.json`, about 8 MB)
   and put it in `models/urdu-handwriting/` at the repo root. (`models/` is ignored by git.)
2. In `backend/.env`:

   ```
   OCR_PROVIDER=urdu
   URDU_OCR_MODEL=../models/urdu-handwriting
   ```

3. Restart the API and upload a photo. The check screen shows what the model read.

The app only needs `onnxruntime`, `opencv-python` and `numpy`, which it already has. No PyTorch.

## Train it again with more photos (the way to make it better)

More of your real lines is the single biggest improvement. Use a separate venv for training
(`pip install -r requirements-train.txt`; it is large because of PyTorch). From `backend/`:

```powershell
# 0. fonts for synthetic data (once)
python scripts/handwriting/download_fonts.py ..\datasets\raw\fonts

# 1. cut new photos into lines (with --model the right way up is found automatically)
python scripts/handwriting/cut_lines.py ..\datasets\raw\handwriting\photos ..\datasets\raw\handwriting\train --model ..\models\urdu-handwriting
#    open train\labels.tsv (UTF-8) and type each line's text: `چینی 2 توڑے`

# 2. synthetic lines (once, ~3 minutes on 4 cores)
python scripts/handwriting/make_synthetic.py ..\datasets\raw\synth --count 120000 --extra-labels ..\datasets\raw\handwriting\train\labels.tsv

# 3. stage A (skip it and reuse your old urdu-pretrain.pt if you have it)
python scripts/handwriting/train_urdu_ocr.py ..\models\urdu-pretrain.pt --synth ..\datasets\raw\synth --steps 5000

# 4. stage B: fine-tune on your lines
python scripts/handwriting/train_urdu_ocr.py ..\models\urdu-finetuned.pt --init ..\models\urdu-pretrain.pt --synth ..\datasets\raw\synth --real ..\datasets\raw\handwriting\train\labels.tsv --val ..\datasets\raw\handwriting\val\labels.tsv --test ..\datasets\raw\handwriting\test\labels.tsv --steps 3000 --lr 3e-4

# 5. export for the app
python scripts/handwriting/train_urdu_ocr.py ..\models\urdu-finetuned.pt --export ..\models\urdu-handwriting

# 6. measure on the held-out pages
python scripts/evaluate.py images --ocr urdu --cases ..\datasets\evaluation\handwriting\cases.json --images ..\datasets\raw\handwriting\test_photos
```

Watch the log: **loss** should fall; **val CER** should fall too. If loss falls but val CER rises,
the model is memorising; the script always keeps the best checkpoint.

## Limits (be honest in the report)

- 104 training lines from **one writer**. Other people's handwriting will read worse until
  their lines are added.
- The test set is small (7 pages, 30 lines), so one line changes the score by a few points.
- Words never seen in training or in the synthetic word list (new brands) are harder.
- Two columns written at different heights can be merged into one line by the line finder.
- Crossed-out lines are read like normal lines; fix them on the check screen.
