"""Helpers shared by the photo pipeline and the evaluation script."""

from functools import lru_cache
from pathlib import Path

from app.services.extraction.numbers import NUMBER_WORDS
from app.services.matching.matcher import CatalogueEntry
from app.services.ocr.postcorrect import build_vocabulary
from app.services.units.registry import get_unit_registry


@lru_cache
def _urdu_words() -> tuple[str, ...]:
    """Common kiryana words not in the catalogue (app/data/urdu_words.txt)."""
    path = Path(__file__).resolve().parents[1] / "data" / "urdu_words.txt"
    lines = path.read_text(encoding="utf-8").splitlines()
    return tuple(ln.strip() for ln in lines if ln.strip() and not ln.startswith("#"))


def ocr_vocabulary(entries: list[CatalogueEntry]) -> set[str]:
    """Every word that may appear in an order: product names, units, number words."""
    units = get_unit_registry()
    phrases = [alias for e in entries for alias in e.aliases] + [e.name for e in entries]
    phrases += ["rupees", "waly", "wala", "ka", "ki", "ke", "chahiye", "white", "kaly"]
    # common Urdu words in written orders, so the Urdu spelling repair leaves them alone
    phrases += ["والا", "والی", "کا", "کی", "کے", "اور", "بھی", "ہر", "آج", "سامان", "نہیں",
                "چاہیے", "بھیج", "دیں", "دو", "بلکہ", "جگہ", "شامل", "کر"]
    phrases += _urdu_words()
    priority = list(units._alias_to_code) + list(NUMBER_WORDS)  # noqa: SLF001
    return build_vocabulary(phrases, priority)
