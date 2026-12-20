"""Step 1 of fine-tuning: cut your order photos into one picture per written line.

    python scripts/make_line_crops.py PHOTO_DIR OUT_DIR

For every photo in PHOTO_DIR it finds the written lines (with the same local
detector the app uses) and saves them as OUT_DIR/lines/<photo>_<n>.png.
It also writes OUT_DIR/labels.csv with one row per line crop:

    file,text
    lines/order7_01.png,
    lines/order7_02.png,

Open labels.csv in Excel or a text editor and type exactly what is written in
each crop (keep the writer's own spelling, e.g. "cheeni" or "چینی"). Leave a row
empty, or delete it, if the crop is not a real line. Save it as UTF-8 CSV.
That file is your training data for scripts/finetune_trocr.py.

Keep OUT_DIR inside datasets/raw/ (ignored by git): customer photos are private.
"""

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image  # noqa: E402

from app.services.ocr.images import load_image  # noqa: E402
from app.services.ocr.trocr import page_lines  # noqa: E402

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()

    lines_dir = args.out_dir / "lines"
    lines_dir.mkdir(parents=True, exist_ok=True)
    labels = args.out_dir / "labels.csv"
    existing: dict[str, str] = {}
    if labels.exists():  # never throw away labels you already typed
        with labels.open(encoding="utf-8-sig", newline="") as f:
            existing = {row["file"]: row["text"] for row in csv.DictReader(f)}

    rows = []
    for photo in sorted(p for p in args.photo_dir.iterdir() if p.suffix.lower() in PHOTO_TYPES):
        # Same cleaning + auto-rotation as the app, so training matches real use.
        crops, degrees = page_lines(load_image(photo.read_bytes()))
        for n, crop in enumerate(crops, start=1):
            name = f"lines/{photo.stem}_{n:02d}.png"
            Image.fromarray(crop).save(args.out_dir / name)
            rows.append({"file": name, "text": existing.get(name, "")})
        print(f"{photo.name}: {len(crops)} lines (turned {degrees} degrees)")

    with labels.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["file", "text"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n{len(rows)} line pictures in {lines_dir}")
    print(f"Now type the text of each line into {labels}")


if __name__ == "__main__":
    main()
