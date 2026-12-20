"""Step 2 of fine-tuning: teach TrOCR your own handwriting, then export it for the app.

    pip install -r requirements-train.txt          # PyTorch + transformers (training only)
    python scripts/finetune_trocr.py DATA_DIR OUT_DIR [--epochs 15] [--base microsoft/trocr-small-handwritten]

DATA_DIR is the folder made by scripts/make_line_crops.py: line pictures plus a
labels.csv you filled in. OUT_DIR gets:

    OUT_DIR/pytorch/   the trained model (PyTorch, for more training later)
    OUT_DIR/app/       the same model as small int8 ONNX files the app can load

To use it in the app, put this in backend/.env and restart the API:

    OCR_PROVIDER=trocr
    TROCR_MODEL=C:/path/to/OUT_DIR/app

Then measure it on photos the model has NOT seen in training:

    python scripts/evaluate.py images --ocr trocr --trocr-model OUT_DIR/app --images DIR

What happens inside (the deep learning part):
  * TrOCR = a vision transformer (encoder) that turns a line picture into feature
    vectors + a text transformer (decoder) that writes the text one token at a time.
  * We start from Microsoft's model that already reads English handwriting, and keep
    training it on YOUR pictures (transfer learning). Loss = cross-entropy between
    the token it predicts and the token you typed in labels.csv.
  * 10% of the lines are kept aside as a validation set. After each epoch we measure
    the character error rate (CER) on them and keep the best epoch, so the model does
    not just memorise the training lines (overfitting).
  * Small random rotations / scaling / blur make each epoch see slightly different
    pictures (data augmentation), which helps a lot with few hundred lines.

Runs on a CPU (slow: roughly 1-3 minutes per epoch per 100 lines) or a GPU if you have one.
Nothing is sent to any online service except the one-time download of the base model.
"""

import argparse
import csv
import random
import shutil
import sys
from pathlib import Path

import torch
from PIL import Image, ImageFilter
from rapidfuzz.distance import Levenshtein
from transformers import TrOCRProcessor, VisionEncoderDecoderModel

MAX_LABEL_TOKENS = 64


def read_labels(data_dir: Path) -> list[tuple[Path, str]]:
    with (data_dir / "labels.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [(data_dir / r["file"], r["text"].strip()) for r in csv.DictReader(f)]
    rows = [(p, t) for p, t in rows if t and p.exists()]
    if len(rows) < 10:
        sys.exit(f"Only {len(rows)} labelled lines found. Label at least 50 (200+ is much better).")
    return rows


def augment(img: Image.Image) -> Image.Image:
    img = img.rotate(random.uniform(-3, 3), expand=True, fillcolor="white")
    scale = random.uniform(0.85, 1.15)
    img = img.resize((max(8, int(img.width * scale)), max(8, int(img.height * scale))))
    if random.random() < 0.3:
        img = img.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 1.0)))
    return img


class LineDataset(torch.utils.data.Dataset):
    def __init__(self, rows, processor, train: bool):
        self.rows, self.processor, self.train = rows, processor, train

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        path, text = self.rows[i]
        img = Image.open(path).convert("RGB")
        if self.train:
            img = augment(img)
        pixels = self.processor(images=img, return_tensors="pt").pixel_values[0]
        ids = self.processor.tokenizer(text, max_length=MAX_LABEL_TOKENS, truncation=True).input_ids
        return pixels, torch.tensor(ids)


def collate(batch):
    pixels = torch.stack([b[0] for b in batch])
    labels = torch.nn.utils.rnn.pad_sequence([b[1] for b in batch], batch_first=True, padding_value=-100)
    return pixels, labels  # -100 = "ignore this position" in the loss


@torch.no_grad()
def cer(model, processor, rows, device) -> float:
    model.eval()
    errors = chars = 0
    for path, text in rows:
        pixels = processor(images=Image.open(path).convert("RGB"), return_tensors="pt").pixel_values.to(device)
        out = model.generate(pixels, max_new_tokens=MAX_LABEL_TOKENS)
        guess = processor.batch_decode(out, skip_special_tokens=True)[0].strip()
        errors += Levenshtein.distance(guess, text)
        chars += max(1, len(text))
    return errors / chars


def export_for_app(pytorch_dir: Path, app_dir: Path) -> None:
    """Convert to ONNX and shrink to int8: the same file layout the app's TrOCR loader reads."""
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from optimum.exporters.onnx import main_export

    tmp = app_dir.parent / "_onnx_fp32"
    main_export(str(pytorch_dir), output=tmp, task="image-to-text", no_post_process=True)
    (app_dir / "onnx").mkdir(parents=True, exist_ok=True)
    for part in ("encoder_model", "decoder_model"):
        quantize_dynamic(tmp / f"{part}.onnx", app_dir / "onnx" / f"{part}_quantized.onnx",
                         weight_type=QuantType.QUInt8)
    for name in ("config.json", "tokenizer.json"):
        shutil.copy(pytorch_dir / name, app_dir / name)
    shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--base", default="microsoft/trocr-small-handwritten",
                    help="model to start from (or a folder from an earlier run's pytorch/)")
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    rows = read_labels(args.data_dir)
    random.shuffle(rows)
    n_val = max(5, len(rows) // 10)
    val, train = rows[:n_val], rows[n_val:]
    print(f"{len(train)} training lines, {len(val)} validation lines, device={device}")

    processor = TrOCRProcessor.from_pretrained(args.base)
    model = VisionEncoderDecoderModel.from_pretrained(args.base).to(device)
    # The decoder needs to know how a sentence starts and which token is padding.
    model.config.decoder_start_token_id = model.config.decoder_start_token_id or processor.tokenizer.cls_token_id
    model.config.pad_token_id = processor.tokenizer.pad_token_id

    loader = torch.utils.data.DataLoader(LineDataset(train, processor, train=True),
                                         batch_size=args.batch, shuffle=True, collate_fn=collate)
    optim = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)

    pytorch_dir = args.out_dir / "pytorch"
    best = cer(model, processor, val, device)
    print(f"before training: validation CER {best:.3f}")
    model.save_pretrained(pytorch_dir)
    processor.save_pretrained(pytorch_dir)

    for epoch in range(1, args.epochs + 1):
        model.train()
        total = 0.0
        for pixels, labels in loader:
            loss = model(pixel_values=pixels.to(device), labels=labels.to(device)).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optim.step()
            optim.zero_grad()
            total += loss.item()
        score = cer(model, processor, val, device)
        mark = ""
        if score < best:
            best, mark = score, "  <- best so far, saved"
            model.save_pretrained(pytorch_dir)
            processor.save_pretrained(pytorch_dir)
        print(f"epoch {epoch:2d}: train loss {total / len(loader):.3f}  validation CER {score:.3f}{mark}")

    print("Exporting the best model for the app (ONNX int8)...")
    export_for_app(pytorch_dir, args.out_dir / "app")
    print(f"Done. Best validation CER {best:.3f}. App model: {args.out_dir / 'app'}")


if __name__ == "__main__":
    main()
