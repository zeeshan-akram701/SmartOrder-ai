"""Make synthetic training lines: Urdu order text drawn with many fonts, then bent and
roughened so it looks more like handwriting.

    python scripts/handwriting/make_synthetic.py OUT_DIR --count 120000 --fonts ../datasets/raw/fonts
            [--extra-labels ../datasets/raw/handwriting/train/labels.tsv]

Why: 150 real lines are far too few to teach a model Urdu letters from zero. 120,000
synthetic lines teach the letter shapes, the shop words (products from catalogue.json,
units from units.json, number words) and the order layouts. Then the model is fine-tuned on
the real lines, which teaches it the writer's own hand.

Labels are written in normal reading order with Western digits ("چینی 2 توڑے"); the picture
shows Western or Urdu digits at random, so the model learns to read both as the same number.
Writes OUT_DIR/*.png and OUT_DIR/labels.tsv (file<TAB>text).
"""

import argparse
import json
import random
import re
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DATA = Path(__file__).resolve().parents[2] / "app" / "data"
URDU = re.compile(r"[\u0600-\u06FF]")
URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
NUMBER_WORDS = ("آدھا آدھی ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ بیس "
                "پچیس تیس چالیس پچاس سو ڈیڑھ ڈھائی سوا").split()
COMMON_UNITS = ("کلو کلو کلو گرام پاؤ من بوری بوریاں توڑا توڑے درجن پیٹی پیٹیاں پیکٹ ڈبہ ڈبے کارٹن "
                "عدد بوتل ٹین لیٹر تھیلا تھیلے").split()
FILLER = ("اور بھی نہیں بلکہ جگہ کی کے کا بھیج دیں بھیجنا دو ہر چاہیے ہونا لکھیں پہلے بھائی شامل "
          "کر آج سامان اس والا").split()
TEMPLATES = [
    "{q} {u} {p}", "{p} {q} {u}", "{p} {q} {u}", "{q} {u} {p}", "{p} {q}{u}", "{q} {u}", "{p}",
    "{p} کے {q} {u}", "{p} کی {q} {u}", "{q} {u} {p} بھیج دیں", "{q} {u} {p} چاہیے",
    "{p} {q} {u} اور {p2} {q2} {u2}", "{q} {u} {p} اور {q2} {u2} {p2}", "{p} {q} {u} نہیں بلکہ {q2} {u2}",
    "{p} کے {q} {u} بھیج دو", "{q} {u} {p} بھی شامل کر دیں", "{p} - {q} {u}",
]


def vocabulary() -> tuple[list[str], list[str]]:
    products, units = set(), set(COMMON_UNITS)
    for p in json.loads((DATA / "catalogue.json").read_text(encoding="utf-8"))["products"]:
        products.update(p["aliases"].get("ur", []))
        if p.get("name_urdu"):
            products.add(p["name_urdu"])
    for u in json.loads((DATA / "units.json").read_text(encoding="utf-8"))["units"].values():
        units.update(a for a in u["aliases"] if URDU.search(a))
    return sorted(products | EXTRA_PRODUCTS), sorted(units)


# Common kiryana words that are not (yet) in the demo catalogue, so the model can still read them.
EXTRA_PRODUCTS = {ln.strip() for ln in (DATA / "urdu_words.txt").read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.startswith("#")}


def quantity(r: random.Random) -> str:
    k = r.random()
    if k < 0.45:
        return str(r.choice([1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 50, 100, 200, 250, 500, 1000]
                            + list(range(1, 60))))
    if k < 0.9:
        return r.choice(NUMBER_WORDS)
    return f"{r.randint(1, 9)}.{r.choice([5, 25])}"


def make_text(r: random.Random, products, units) -> str:
    text = r.choice(TEMPLATES).format(p=r.choice(products), p2=r.choice(products), q=quantity(r),
                                      q2=quantity(r), u=r.choice(units), u2=r.choice(units))
    if r.random() < 0.08:
        text = " ".join(r.sample(FILLER, r.randint(2, 5))) + " " + text
    return " ".join(text.split())


def draw(text: str, fonts: list[str], r: random.Random) -> np.ndarray | None:
    """Text -> uint8 picture (white background, black ink), at most 64 px high."""
    font = ImageFont.truetype(r.choice(fonts), r.randint(40, 60), layout_engine=ImageFont.Layout.RAQM)
    shown = text.translate(URDU_DIGITS) if r.random() < 0.35 else text
    if r.random() < 0.3:
        shown = shown.replace(" ", "  ")
    left, top, right, bottom = font.getbbox(shown, direction="rtl")
    img = Image.new("L", (right - left + 60, bottom - top + 60), 255)
    ImageDraw.Draw(img).text((30 - left, 30 - top), shown, font=font, fill=0, direction="rtl")
    ink = 255 - np.array(img)
    h, w = ink.shape
    slant = r.uniform(-0.35, 0.25)  # handwriting leans
    ink = cv2.warpAffine(ink, np.float32([[1, slant, -slant * h / 2], [0, 1, 0]]), (w, h))
    ink = cv2.warpAffine(ink, cv2.getRotationMatrix2D((w / 2, h / 2), r.uniform(-3, 3), 1), (w, h))
    if r.random() < 0.8:  # smooth random wobble: no two letters look exactly the same
        rng = np.random.default_rng(r.randrange(1 << 30))
        amp = r.uniform(1.5, 4.0) * 70
        dx = cv2.GaussianBlur((rng.random((h, w)) * 2 - 1).astype(np.float32), (0, 0), 12) * amp
        dy = cv2.GaussianBlur((rng.random((h, w)) * 2 - 1).astype(np.float32), (0, 0), 12) * amp
        xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        ink = cv2.remap(ink, xx + dx, yy + dy, cv2.INTER_LINEAR)
    ink = cv2.resize(ink, (max(8, int(w * r.uniform(0.75, 1.3))), h))
    ink = (ink > r.randint(90, 170)).astype(np.uint8)  # binary, like the app's ink mask
    k = r.random()
    if k < 0.3:  # thicker pen
        ink = cv2.dilate(ink, np.ones((r.choice([2, 3]), r.choice([2, 3])), np.uint8))
    elif k < 0.45:  # thinner pen
        ink = cv2.erode(ink, np.ones((2, 2), np.uint8))
    if r.random() < 0.3:  # stray dots
        for _ in range(r.randint(1, 4)):
            cv2.circle(ink, (r.randrange(ink.shape[1]), r.randrange(ink.shape[0])), r.randint(1, 3), 1, -1)
    ys, xs = np.where(ink > 0)
    if not len(xs):
        return None
    out = np.where(np.pad(ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1], 6) > 0, 0, 255).astype(np.uint8)
    if out.shape[0] > 64:
        out = cv2.resize(out, (max(8, int(out.shape[1] * 64 / out.shape[0])), 64), interpolation=cv2.INTER_AREA)
    return out


def _worker(job):
    worker, count, out_dir, fonts, extra = job
    r = random.Random(1000 + worker)
    products, units = vocabulary()
    rows = []
    for i in range(count):
        text = r.choice(extra) if extra and r.random() < 0.15 else make_text(r, products, units)
        img = draw(text, fonts, r)
        if img is None or img.shape[1] > 1400:
            continue
        name = f"{worker}_{i:06d}.png"
        cv2.imwrite(str(Path(out_dir) / name), img)
        rows.append(f"{name}\t{text}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--count", type=int, default=120000)
    ap.add_argument("--fonts", type=Path, default=Path("../datasets/raw/fonts"))
    ap.add_argument("--extra-labels", type=Path, help="also draw the texts of your labelled lines")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    from PIL import features

    if not features.check("raqm"):
        sys.exit("Pillow was installed without 'raqm' text shaping, so Urdu letters would not join. "
                 "Install Pillow from the official wheel (pip install --force-reinstall pillow); on Windows "
                 "also put fribidi-0.dll next to python.exe (see Pillow docs, 'Text layout').")
    fonts = sorted(str(p) for p in args.fonts.glob("*.ttf"))
    if not fonts:
        sys.exit(f"No fonts in {args.fonts}. Run scripts/handwriting/download_fonts.py first.")
    extra = []
    if args.extra_labels:
        extra = [ln.split("\t", 1)[1].strip() for ln in args.extra_labels.read_text(encoding="utf-8").splitlines()
                 if "\t" in ln and ln.split("\t", 1)[1].strip()]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    per = args.count // args.workers
    with Pool(args.workers) as pool:
        parts = pool.map(_worker, [(w, per, str(args.out_dir), fonts, extra) for w in range(args.workers)])
    rows = [row for part in parts for row in part]
    (args.out_dir / "labels.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{len(rows)} synthetic lines in {args.out_dir}")


if __name__ == "__main__":
    main()
