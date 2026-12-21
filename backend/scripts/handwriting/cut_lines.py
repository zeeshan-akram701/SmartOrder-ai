"""Step 1: cut your order photos into one picture per written line, ready to label.

    python scripts/handwriting/cut_lines.py PHOTO_DIR OUT_DIR [--model ../models/urdu-handwriting]
                                            [--turn order5=90 order9=270]

Uses the same line finder as the app (app/services/ocr/lines.py). Writes
OUT_DIR/<photo>_<n>.png and OUT_DIR/labels.tsv (file<TAB>text, text empty).

Which way is up? With --model, the trained model picks the way it reads best (like the
app does). Without a model the script keeps the photo as it is, unless you say
--turn NAME=DEGREES (degrees counter-clockwise: 90, 180 or 270) for sideways photos.
Look at a few crops: if one is upside down or sideways, fix --turn and run again.

Then open labels.tsv in a text editor (UTF-8) and type exactly what each picture says,
in normal Urdu reading order, with Western digits: `چینی 2 توڑے`. Leave the text empty
for crops that are not a real line (a stray mark, a crossed-out line): they are skipped.
Running again keeps the labels you already typed.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402

from app.services.ocr.images import load_image  # noqa: E402
from app.services.ocr.lines import best_angle, find_lines, ink_mask, rotate  # noqa: E402

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--model", help="trained model folder: picks the right way up automatically")
    ap.add_argument("--turn", nargs="*", default=[], help="NAME=DEGREES for sideways photos")
    args = ap.parse_args()
    turns = {k: float(v) for k, v in (t.split("=") for t in args.turn)}
    reader = None
    if args.model:
        from app.services.ocr.urdu import UrduHandwritingProvider
        reader = UrduHandwritingProvider(args.model)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    labels = args.out_dir / "labels.tsv"
    old = {}
    if labels.exists():
        for ln in labels.read_text(encoding="utf-8").splitlines():
            if "\t" in ln:
                name, text = ln.split("\t", 1)
                old[name] = text
    rows = []
    for photo in sorted(p for p in args.photo_dir.iterdir() if p.suffix.lower() in PHOTO_TYPES):
        mask = ink_mask(load_image(photo.read_bytes()))
        if photo.stem in turns or reader is None:
            angle = best_angle(mask, turns.get(photo.stem, 0))
        else:
            angle = float(reader.read(photo.read_bytes()).metadata["rotation"])
        crops = find_lines(rotate(mask, angle))
        for n, crop in enumerate(crops, start=1):
            name = f"{photo.stem}_{n:02d}.png"
            cv2.imwrite(str(args.out_dir / name), crop.image)
            rows.append(f"{name}\t{old.get(name, '')}")
        print(f"{photo.name}: {len(crops)} lines (turned {angle:.1f} degrees)")
    labels.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"\n{len(rows)} line pictures. Now type the text of each one into {labels}")


if __name__ == "__main__":
    main()
