"""Helpers shared by the photo pipeline and the evaluation script."""

from app.services.extraction.numbers import NUMBER_WORDS
from app.services.matching.matcher import CatalogueEntry
from app.services.ocr.postcorrect import build_vocabulary
from app.services.units.registry import get_unit_registry


def ocr_vocabulary(entries: list[CatalogueEntry]) -> set[str]:
    """Every word that may appear in an order: product names, units, number words."""
    units = get_unit_registry()
    phrases = [alias for e in entries for alias in e.aliases] + [e.name for e in entries]
    phrases += ["rupees", "waly", "wala", "ka", "ki", "ke", "chahiye", "white", "kaly"]
    priority = list(units._alias_to_code) + list(NUMBER_WORDS)  # noqa: SLF001
    return build_vocabulary(phrases, priority)
