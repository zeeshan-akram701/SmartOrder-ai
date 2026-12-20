"""Knows every unit spelling ('ture', 'توڑے', 'dozen' ...) and its canonical name.

The data lives in app/data/units.json so it can be changed without touching code.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.services.extraction.normalizer import has_urdu, normalize_phrase, urdu_key

UNITS_FILE = Path(__file__).resolve().parents[2] / "data" / "units.json"


@dataclass(frozen=True)
class UnitInfo:
    code: str
    label: str
    label_ur: str


class UnitRegistry:
    def __init__(self, data: dict) -> None:
        self.units: dict[str, UnitInfo] = {}
        self._alias_to_code: dict[str, str] = {}
        for code, info in data["units"].items():
            self.units[code] = UnitInfo(code=code, label=info["label"], label_ur=info["label_ur"])
            self._alias_to_code[normalize_phrase(code)] = code
            for alias in info["aliases"]:
                self._alias_to_code[normalize_phrase(alias)] = code
        self.base_units: set[str] = set(data.get("base_units", []))
        self.rules: list[dict] = data.get("rules", [])
        self.max_alias_words = max(len(a.split()) for a in self._alias_to_code)
        self._urdu_keys = {urdu_key(a): c for a, c in self._alias_to_code.items() if has_urdu(a)}

    def lookup(self, word: str) -> str | None:
        """'ture' -> 'tura', 'KG' -> 'kg', 'cheeni' -> None."""
        return self._alias_to_code.get(normalize_phrase(word))

    def lookup_fuzzy(self, word: str) -> str | None:
        """Urdu spellings that sound like a unit: 'دبڑے' ~ 'ڈبے' (box)."""
        exact = self.lookup(word)
        if exact or not has_urdu(word):
            return exact
        key = urdu_key(word)
        # Exact sound match only: a looser match turned 'گرم' (garam) into 'گرام' (gram).
        return self._urdu_keys.get(key)

    def is_known(self, code: str | None) -> bool:
        return code in self.units


@lru_cache
def get_unit_registry() -> UnitRegistry:
    return UnitRegistry(json.loads(UNITS_FILE.read_text(encoding="utf-8")))
