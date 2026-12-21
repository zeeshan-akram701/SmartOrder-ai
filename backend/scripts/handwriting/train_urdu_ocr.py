"""Step 2: train the Urdu handwriting model (CRNN + CTC), then export it for the app.

Two stages (both on a laptop CPU):

  # A. learn Urdu letters and shop words from synthetic lines (about 2 hours)
  python scripts/handwriting/train_urdu_ocr.py ../models/urdu-pretrain.pt --synth ../datasets/raw/synth --steps 10000

  # B. fine-tune on YOUR labelled lines (mixed with some synthetic, so it does not forget)
  python scripts/handwriting/train_urdu_ocr.py ../models/urdu-finetuned.pt --init ../models/urdu-pretrain.pt ^
      --synth ../datasets/raw/synth --real ../datasets/raw/handwriting/train/labels.tsv ^
      --val ../datasets/raw/handwriting/val/labels.tsv --real-frac 0.5 --steps 3000 --lr 3e-4

  # C. export for the app (ONNX, about 8 MB) and point backend/.env at it
  python scripts/handwriting/train_urdu_ocr.py ../models/urdu-finetuned.pt --export ../models/urdu-handwriting

What happens inside (the deep-learning part):
  * Model: CNN (6 conv layers) -> 2-layer bidirectional LSTM -> one score per character
    for every 4-pixel-wide slice of the line. About 2 million parameters.
  * Loss: CTC. We only tell the model the text of the line, not where each letter is;
    CTC sums over all possible alignments. Urdu goes right-to-left, so labels are flipped
    to left-to-right "visual" order for training and flipped back when reading.
  * Augmentation: every time a real line is used it is slanted, rotated, wobbled,
    stretched and made thicker/thinner at random, so 150 lines look like thousands.
  * Model selection: after every --eval-every steps we measure CER (character error
    rate) on --val lines the model never trains on, and keep the best checkpoint.
    --test lines are only reported, never used to choose.
"""

import argparse
import json
import math
import os
import random
import re
import sys
import time
import unicodedata
from pathlib import Path

import cv2
import numpy as np
import torch
from rapidfuzz.distance import Levenshtein
from torch import nn

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.ocr.urdu import prepare, visual_to_logical  # noqa: E402

HEIGHT = 40


def normalize(text: str) -> str:
    """One spelling per letter/digit, so the model is not punished for invisible differences."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک").replace("ه", "ہ")
    text = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    text = text.replace("—", "-").replace("ـ", "")
    return " ".join(text.split())


class CRNN(nn.Module):
    def __init__(self, n_classes: int):
        super().__init__()

        def block(i, o):
            return [nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True)]

        self.cnn = nn.Sequential(
            *block(1, 32), nn.MaxPool2d(2, 2),                      # 20 x W/2
            *block(32, 64), nn.MaxPool2d(2, 2),                     # 10 x W/4
            *block(64, 128), *block(128, 128), nn.MaxPool2d((2, 1), (2, 1)),   # 5
            *block(128, 192), *block(192, 192), nn.MaxPool2d((2, 1), (2, 1)),  # 2
            nn.Conv2d(192, 256, (2, 1), bias=False), nn.BatchNorm2d(256), nn.ReLU(inplace=True),
            nn.Dropout(0.2))
        self.rnn = nn.LSTM(256, 160, num_layers=2, bidirectional=True, batch_first=True, dropout=0.2)
        self.fc = nn.Linear(320, n_classes)

    def forward(self, x):  # x: (batch, 1, 40, width) -> (batch, width/4, classes)
        f = self.cnn(x).squeeze(2).permute(0, 2, 1)
        f, _ = self.rnn(f)
        return self.fc(f)


def augment(img: np.ndarray, r: random.Random) -> np.ndarray:
    ink = 255 - img
    h, w = ink.shape
    ink = np.pad(ink, ((h // 4, h // 4), (10, 10)))
    h, w = ink.shape
    slant = r.uniform(-0.2, 0.2)
    ink = cv2.warpAffine(ink, np.float32([[1, slant, -slant * h / 2], [0, 1, 0]]), (w, h))
    ink = cv2.warpAffine(ink, cv2.getRotationMatrix2D((w / 2, h / 2), r.uniform(-3, 3), 1), (w, h))
    if r.random() < 0.6:
        rng = np.random.default_rng(r.randrange(1 << 30))
        amp = r.uniform(1, 3) * 60
        dx = cv2.GaussianBlur((rng.random((h, w)) * 2 - 1).astype(np.float32), (0, 0), 10) * amp
        dy = cv2.GaussianBlur((rng.random((h, w)) * 2 - 1).astype(np.float32), (0, 0), 10) * amp
        xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        ink = cv2.remap(ink, xx + dx, yy + dy, cv2.INTER_LINEAR)
    ink = cv2.resize(ink, (max(8, int(w * r.uniform(0.8, 1.25))), h))
    k = r.random()
    if k < 0.2:
        ink = cv2.dilate(ink, np.ones((2, 2), np.uint8))
    elif k < 0.35:
        ink = cv2.erode(ink, np.ones((2, 2), np.uint8))
    return 255 - ink


def load_rows(tsv: Path | None) -> list[tuple[str, str]]:
    if not tsv:
        return []
    rows = []
    for ln in tsv.read_text(encoding="utf-8").splitlines():
        if "\t" in ln:
            name, text = ln.split("\t", 1)
            if text.strip():
                rows.append((str(tsv.parent / name), normalize(text)))
    return rows


def batch_tensor(images: list[np.ndarray]) -> torch.Tensor:
    width = int(math.ceil(max(i.shape[-1] for i in images) / 4) * 4)
    x = np.zeros((len(images), 1, HEIGHT, width), np.float32)
    for k, i in enumerate(images):
        x[k, 0, :, : i.shape[-1]] = i[0, 0]
    return torch.from_numpy(x)


def greedy(logits: torch.Tensor, charset: str) -> str:
    out, prev = [], 0
    for k in logits.argmax(-1).tolist():
        if k not in (0, prev):
            out.append(charset[k - 1])
        prev = k
    return " ".join(visual_to_logical("".join(out)).split())


@torch.no_grad()
def evaluate(model, rows, charset, show: int = 0) -> tuple[float, float]:
    model.eval()
    errors = chars = exact = 0
    for n, (path, text) in enumerate(rows):
        guess = greedy(model(torch.from_numpy(prepare(cv2.imread(path, 0), HEIGHT)))[0], charset)
        errors += Levenshtein.distance(guess, text)
        chars += max(1, len(text))
        exact += guess == text
        if n < show:
            print(f"   want: {text}\n   read: {guess}")
    model.train()
    return errors / max(1, chars), exact / max(1, len(rows))


def export(checkpoint: Path, out_dir: Path) -> None:
    ck = torch.load(checkpoint, map_location="cpu")
    model = CRNN(len(ck["charset"]) + 1)
    model.load_state_dict(ck["model"])
    model.eval()
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(model, torch.zeros(1, 1, HEIGHT, 400), str(out_dir / "model.onnx"),
                      input_names=["image"], output_names=["logits"],
                      dynamic_axes={"image": {3: "width"}, "logits": {1: "steps"}},
                      opset_version=17, dynamo=False)
    meta = {"charset": ck["charset"], "height": HEIGHT, "architecture": "CRNN-CTC v1",
            "trained": ck.get("info", {})}
    (out_dir / "charset.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Exported to {out_dir} (model.onnx + charset.json)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("checkpoint", type=Path, help="where to save (or, with --export, which to export)")
    ap.add_argument("--export", type=Path, help="export CHECKPOINT to this folder for the app and stop")
    ap.add_argument("--synth", type=Path, help="folder from make_synthetic.py")
    ap.add_argument("--real", type=Path, help="labels.tsv of your labelled training lines")
    ap.add_argument("--val", type=Path, help="labels.tsv of lines used to pick the best checkpoint")
    ap.add_argument("--test", type=Path, help="labels.tsv of held-out lines (only reported)")
    ap.add_argument("--init", type=Path, help="start from this checkpoint (fine-tuning)")
    ap.add_argument("--steps", type=int, default=10000)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--real-frac", type=float, default=0.5, help="share of each batch taken from --real")
    ap.add_argument("--eval-every", type=int, default=500)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    if args.export:
        return export(args.checkpoint, args.export)

    torch.set_num_threads(os.cpu_count() or 4)
    r = random.Random(args.seed)
    torch.manual_seed(args.seed)
    synth = load_rows(args.synth / "labels.tsv") if args.synth else []
    real, val, test = load_rows(args.real), load_rows(args.val), load_rows(args.test)
    synth_val, synth = synth[-300:], synth[:-300]
    synth.sort(key=lambda row: len(row[1]))  # neighbours have similar widths: less padding, faster

    if args.init:
        ck = torch.load(args.init, map_location="cpu")
        charset = ck["charset"]
    else:
        chars = set()
        for _, text in synth + real:
            chars.update(text)
        charset = "".join(sorted(chars))
    index = {c: i + 1 for i, c in enumerate(charset)}  # 0 = CTC blank
    model = CRNN(len(charset) + 1)
    if args.init:
        model.load_state_dict(ck["model"])
    params = sum(p.numel() for p in model.parameters()) / 1e6
    print(f"{len(synth)} synthetic, {len(real)} real, {len(val)} val, {len(test)} test lines; "
          f"{len(charset)} characters; {params:.2f}M parameters", flush=True)

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=args.steps, pct_start=0.05)
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    info = {"steps": args.steps, "synthetic": len(synth), "real": len(real), "init": str(args.init or "")}

    def pick_score():
        if val:
            return evaluate(model, val, charset)[0]
        return evaluate(model, synth_val[:150], charset)[0]

    best = pick_score() if args.init else float("inf")
    if test:
        print(f"step 0: test CER {evaluate(model, test, charset)[0]:.3f}", flush=True)
    t0, running = time.time(), None
    for step in range(1, args.steps + 1):
        images, targets, lengths, anchor = [], [], [], None
        while len(images) < args.batch:
            if real and (not synth or r.random() < args.real_frac):
                path, text = r.choice(real)
                img = augment(cv2.imread(path, 0), r)
            else:
                anchor = r.randrange(len(synth)) if anchor is None else anchor
                path, text = synth[min(len(synth) - 1, max(0, anchor + r.randint(-200, 200)))]
                img = cv2.imread(path, 0)
                if r.random() < 0.3:
                    img = augment(img, r)
            x = prepare(img, HEIGHT)
            ids = [index[c] for c in visual_to_logical(text) if c in index]
            if not ids or 2 * len(ids) + 2 > x.shape[-1] // 4:  # line too short for its text
                continue
            images.append(x)
            targets.extend(ids)
            lengths.append(len(ids))
        log_probs = model(batch_tensor(images)).log_softmax(-1).permute(1, 0, 2)
        steps_t = torch.full((len(images),), log_probs.shape[0], dtype=torch.long)
        loss = ctc(log_probs, torch.tensor(targets), steps_t, torch.tensor(lengths))
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5)
        opt.step()
        sched.step()
        running = loss.item() if running is None else 0.98 * running + 0.02 * loss.item()
        if step % args.eval_every == 0 or step == args.steps:
            score = pick_score()
            msg = f"step {step}: loss {running:.3f}  {'val' if val else 'synthetic-val'} CER {score:.3f}"
            if test:
                msg += f"  test CER {evaluate(model, test, charset)[0]:.3f}"
            if score <= best:
                best = score
                torch.save({"model": model.state_dict(), "charset": charset, "info": info}, args.checkpoint)
                msg += "  <- best, saved"
            print(f"{msg}  ({time.time() - t0:.0f}s)", flush=True)
    print(f"Done. Best CER {best:.3f}. Checkpoint: {args.checkpoint}")


if __name__ == "__main__":
    main()
