"""Measure how well SmartOrder reads voice notes and photos.

    python scripts/evaluate.py voice                 # all cases in datasets/evaluation/voice
    python scripts/evaluate.py images --images DIR   # photos named <case id>.jpg in DIR
    python scripts/evaluate.py images --ocr urdu --cases ../datasets/evaluation/handwriting/cases.json --images DIR

For every case we run the REAL pipeline (speech/OCR -> clean-up -> parser ->
catalogue matcher -> unit rules) and compare the order lines with the expected
ones. We report:
  - text CER: character error rate of the transcript vs the reference text (lower is better)
  - line precision / recall / F1: a line counts only if product, quantity AND unit are all right
  - product recall: how many expected products were found at all (quantity ignored)
This needs no database: it uses a temporary in-memory one with the seed catalogue.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from rapidfuzz.distance import Levenshtein
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import app.models  # noqa: E402,F401
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.repositories.catalogue import load_entries, load_rules  # noqa: E402
from app.seed.load import seed  # noqa: E402
from app.services.drafts.lines import line_from_parsed  # noqa: E402
from app.services.extraction.normalizer import normalize_text  # noqa: E402
from app.services.extraction.parser import parse_order_text  # noqa: E402
from app.services.matching.matcher import CatalogueMatcher  # noqa: E402
from app.services.units.registry import get_unit_registry  # noqa: E402


def catalogue():
    engine = create_engine("sqlite+pysqlite:///:memory:", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    seed(db)
    entries = load_entries(db)
    return entries, load_rules(db)


def extract(text: str, entries, rules) -> list[tuple]:
    units = get_unit_registry()
    s = get_settings()
    matcher = CatalogueMatcher(entries, s.match_auto_accept_score, s.match_min_margin,
                               s.match_candidate_min_score, s.match_max_candidates)
    sku = {e.product_id: e.sku for e in entries}
    out = []
    for parsed in parse_order_text(text, units):
        line = line_from_parsed(parsed, matcher, units, rules)
        # An ambiguous line counts as its top candidate only for "product recall".
        top = line.product_id or (line.candidates[0]["product_id"] if line.candidates else None)
        top_sku = sku.get(line.product_id) or next(
            (e.sku for e in entries if str(e.product_id) == str(top)), None)
        out.append((sku.get(line.product_id), line.quantity_original, line.unit_original, top_sku))
    return out


def cer(hyp: str, ref: str) -> float:
    h, r = normalize_text(hyp).replace(" ", ""), normalize_text(ref).replace(" ", "")
    for ch in "،۔.,":
        h, r = h.replace(ch, ""), r.replace(ch, "")
    return Levenshtein.distance(h, r) / max(1, len(r))


def score(got: list[tuple], expect: list[list]) -> dict:
    want = [(s, float(q), u) for s, q, u in expect]
    have = [(s, float(q) if q is not None else None, u) for s, q, u, _ in got]
    remaining = list(have)
    correct = 0
    for w in want:
        if w in remaining:
            remaining.remove(w)
            correct += 1
    top_skus = [t for *_, t in got]
    found = sum(1 for s, _, _ in want if s in top_skus)
    return {"correct": correct, "predicted": len(have), "expected": len(want), "product_found": found}


def summarize(rows: list[dict]) -> dict:
    c = sum(r["correct"] for r in rows)
    p = sum(r["predicted"] for r in rows)
    e = sum(r["expected"] for r in rows)
    f = sum(r["product_found"] for r in rows)
    prec = c / p if p else 0
    rec = c / e if e else 0
    return {
        "cases": len(rows),
        "line_precision": round(prec, 3),
        "line_recall": round(rec, 3),
        "line_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0,
        "product_recall": round(f / e, 3) if e else 0,
        "mean_cer": round(sum(r["cer"] for r in rows) / len(rows), 3) if rows else None,
        "perfect_cases": sum(1 for r in rows if r["correct"] == r["expected"] == r["predicted"]),
    }


def run_voice(args) -> list[dict]:
    from app.services.speech.whisper import FasterWhisperProvider

    folder = ROOT / "datasets" / "evaluation" / "voice"
    cases = json.loads((folder / "cases.json").read_text(encoding="utf-8"))["cases"]
    s = get_settings()
    stt = FasterWhisperProvider(args.model or s.whisper_model_size, s.whisper_device,
                                s.whisper_compute_type, s.whisper_download_root or None)
    entries, rules = catalogue()
    rows = []
    for case in cases:
        if args.only and case["id"] not in args.only:
            continue
        t = time.time()
        result = stt.transcribe(str(folder / f"{case['id']}.mp3"), None)
        got = extract(result.text, entries, rules)
        row = {"id": case["id"], "seconds": round(time.time() - t, 1), "audio_s": result.duration_seconds,
               "lang": result.language, "transcript": result.text, "cer": round(cer(result.text, case["text"]), 3),
               "got": got, **score(got, case["expect"])}
        rows.append(row)
        mark = "OK " if row["correct"] == row["expected"] == row["predicted"] else "   "
        print(f"{mark}{case['id']:<20} {row['correct']}/{row['expected']} lines  CER {row['cer']:.2f}  "
              f"{row['seconds']}s  | {result.text}")
    return rows


def run_images(args) -> list[dict]:
    from app.services.ocr.postcorrect import correct_text
    from app.services.ocr.rapid import RapidOCRProvider
    from app.services.ocr.trocr import TrOCRProvider
    from app.services.ocr_service import ocr_vocabulary

    cases_file = Path(args.cases) if args.cases else ROOT / "datasets" / "evaluation" / "images" / "cases.json"
    cases = json.loads(cases_file.read_text(encoding="utf-8"))["cases"]
    photos = Path(args.images)
    entries, rules = catalogue()
    vocab = ocr_vocabulary(entries)
    if args.ocr == "urdu":
        from app.services.ocr.urdu import UrduHandwritingProvider

        ocr = UrduHandwritingProvider(args.urdu_model)
    else:
        ocr = TrOCRProvider(args.trocr_model) if args.ocr == "trocr" else RapidOCRProvider()
    rows = []
    for case in cases:
        path = next((p for p in photos.glob(f"{case['id']}.*")), None)
        if path is None:
            print(f"skip {case['id']}: no photo in {photos}")
            continue
        t = time.time()
        try:
            raw = ocr.read(path.read_bytes()).text
        except Exception as exc:  # noqa: BLE001
            raw = ""
            print(f"   {case['id']}: OCR failed: {exc}")
        fixed = correct_text(raw, vocab)
        for label, text in (("raw", raw), ("corrected", fixed)):
            got = extract(text, entries, rules)
            row = {"id": f"{case['id']} ({label})", "seconds": round(time.time() - t, 1),
                   "transcript": text, "cer": round(cer(text, case["text"]), 3), "got": got,
                   **score(got, case["expect"])}
            rows.append(row)
            print(f"   {row['id']:<28} {row['correct']}/{row['expected']} lines  CER {row['cer']:.2f}  "
                  f"| {text!r}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["voice", "images"])
    ap.add_argument("--images", default=str(ROOT / "datasets" / "raw" / "images"))
    ap.add_argument("--ocr", default="rapidocr", choices=["rapidocr", "trocr", "urdu"])
    ap.add_argument("--urdu-model", default=str(ROOT / "models" / "urdu-handwriting"),
                    help="folder with model.onnx + charset.json of the Urdu handwriting model")
    ap.add_argument("--cases", help="ground-truth file (default: datasets/evaluation/images/cases.json)")
    ap.add_argument("--trocr-model", default="Xenova/trocr-small-handwritten",
                    help="Hugging Face repo id or a local folder with a fine-tuned model")
    ap.add_argument("--model", help="Whisper size to test, e.g. base, small, medium")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", help="write full results as JSON here")
    args = ap.parse_args()
    rows = run_voice(args) if args.kind == "voice" else run_images(args)
    if args.kind == "images":
        for label in ("raw", "corrected"):
            part = [r for r in rows if r["id"].endswith(f"({label})")]
            if part:
                print(f"\nSUMMARY ({label} OCR):", json.dumps(summarize(part)))
    else:
        print("\nSUMMARY:", json.dumps(summarize(rows)))
    if args.out:
        Path(args.out).write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
