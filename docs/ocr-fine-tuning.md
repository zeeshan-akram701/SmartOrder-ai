# Teaching the OCR your own handwriting (fine-tuning)

Out of the box, the photo reader gets about **1 in 3 order lines fully right** on our 4 test
photos, and **none** of the Urdu handwritten lines (see [evaluation.md](evaluation.md)).
That is normal: the models were trained on other people's writing. The fix is the core
deep-learning part of this project: **fine-tune a handwriting model on your own labelled
photos**. Everything runs on your laptop. No cloud API is used, at training time or in the app.

## The model: TrOCR

TrOCR (Microsoft) has two parts:

1. **Encoder**: a vision transformer. It cuts a picture of one written line into small
   patches and turns them into feature vectors.
2. **Decoder**: a text transformer. It looks at those vectors and writes the text one
   token (a piece of a word) at a time.

We start from `microsoft/trocr-small-handwritten` (62 M parameters, already reads English
handwriting) and keep training it on your lines. This is **transfer learning**: you need
hundreds of labelled lines instead of millions. Its tokenizer already covers Urdu letters
(checked: `2 توڑے چینی` round-trips), so the same recipe works for Urdu script. Urdu will need
more examples than Roman Urdu, because the model starts with no Urdu reading skill.

In the app, the model runs as int8 ONNX files (about 60 MB) with ONNX Runtime, so the app
never needs PyTorch.

## Step 0: collect photos

- Aim for **50+ photos / 300+ lines** to start. More writers, pens, papers and lighting = better.
- Include the hard cases: Urdu script, mixed Urdu + numbers, crossed-out words, sideways photos.
- Put them in `datasets/raw/handwriting/photos/` (this folder is ignored by git, so customer
  photos are never uploaded).
- Keep about 10 photos apart in `datasets/raw/handwriting/test_photos/` and **never train on them**.
  You need them to measure honestly at the end.

## Step 1: cut photos into lines and label them

```powershell
cd backend
python scripts/make_line_crops.py ..\datasets\raw\handwriting\photos ..\datasets\raw\handwriting\train
```

This uses the exact same cleaning (ink only, auto-rotate) and line finder as the app, so the
training pictures look like what the model sees in real use. It writes:

- `train/lines/*.png`: one picture per written line
- `train/labels.csv`: `file,text` with the text empty

Open `labels.csv` (Excel: *Data → From Text/CSV*, UTF-8) and type **exactly what is written**
in each line picture, with the writer's spelling (`kaly chaany`, `چینی`, `2 peti`). Leave the
text empty for crops that are not real lines (they are skipped). Save as **CSV UTF-8**.
Running the script again keeps labels you already typed.

> Look at a few crops first. If the line finder cuts a line in half or merges two lines,
> label what is actually in the picture. If this happens a lot, tell Claude: the line
> finder (detector) can be tuned or fine-tuned too.

## Step 2: train

Use a **separate** virtual environment (PyTorch is large, about 1 GB):

```powershell
cd backend
python -m venv .venv-train
.venv-train\Scripts\Activate.ps1
pip install -r requirements-train.txt
python scripts/finetune_trocr.py ..\datasets\raw\handwriting\train ..\models\my-trocr --epochs 15
```

What you will see:

```
270 training lines, 30 validation lines, device=cpu
before training: validation CER 0.512
epoch  1: train loss 2.310  validation CER 0.431  <- best so far, saved
epoch  2: train loss 1.540  validation CER 0.322  <- best so far, saved
...
```

- **train loss** should go down. **validation CER** (character error rate on 10% of lines the
  model doesn't train on) should go down too. If loss keeps falling but CER goes up, the model
  is memorising (overfitting): the script keeps the best epoch automatically.
- On a laptop CPU expect a few minutes per epoch per 100 lines. A GPU is much faster.
- Useful knobs: `--epochs`, `--lr` (learning rate, default 3e-5), `--batch`, and
  `--base models/my-trocr/pytorch` to continue from an earlier run when you add more labels.
- Data augmentation (small random rotations, scaling, blur) is built in.

At the end it exports `models/my-trocr/app/` (int8 ONNX, the layout the app loads).
`models/` weights are ignored by git.

## Step 3: measure on photos the model has never seen

Add ground truth for your test photos in a cases file (same format as
`datasets/evaluation/images/cases.json`), then:

```powershell
python scripts/evaluate.py images --ocr trocr --trocr-model ..\models\my-trocr\app --images ..\datasets\raw\handwriting\test_photos
python scripts/evaluate.py images --ocr rapidocr --images ..\datasets\raw\handwriting\test_photos
```

Compare **line F1** and **product recall** with the numbers in `evaluation.md`. This
before/after table is the main result for your report.

## Step 4: use it in the app

In `backend/.env`:

```
OCR_PROVIDER=trocr
TROCR_MODEL=C:/full/path/to/models/my-trocr/app
```

Restart the API. Photo orders now use your model. The review step stays: a person still
checks the text and the draft before anything is confirmed.

## What was tested here

The whole kit (crop → label → train → export → load in the app) was run once on this
repo's 4 photos with throwaway labels, to prove the plumbing works. Exporting the untouched
base model through `finetune_trocr.py` gives the same readings as the downloaded model, so
the export is faithful. No real fine-tuning has been done yet: that needs your labelled lines.

## Ideas for later

- Fine-tune the line **detector** too, if lines are often cut or merged.
- Try `microsoft/trocr-base-handwritten` (334 M parameters): more accurate, slower on CPU.
- For Urdu-only notes, a CRNN/SVTR recogniser with an Urdu character list (PaddleOCR
  training tools) is a lighter alternative to compare against.
