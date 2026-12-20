"""Reads quantities written as digits, fractions or words (English, Roman Urdu, Urdu)."""

import re

NUMBER_WORDS: dict[str, float] = {
    # English
    "half": 0.5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100,
    # Roman Urdu
    "aadha": 0.5, "adha": 0.5, "aada": 0.5, "aadhi": 0.5, "adhi": 0.5,
    "ek": 1, "aik": 1, "ik": 1, "aek": 1,
    "do": 2, "doh": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "chār": 4,
    "panch": 5, "paanch": 5, "panj": 5, "chay": 6, "chhe": 6, "che": 6, "chey": 6, "chhay": 6,
    "saat": 7, "sat": 7, "aath": 8, "ath": 8, "aat": 8, "nau": 9, "no": 9, "das": 10, "dus": 10,
    "gyarah": 11, "giyara": 11, "barah": 12, "bara": 12, "baara": 12, "pandrah": 15, "pandra": 15,
    "bees": 20, "bis": 20, "pachees": 25, "pachis": 25, "tees": 30, "chalees": 40, "chalis": 40,
    "pachas": 50, "pachaas": 50, "sau": 100, "so": 100,
    "derh": 1.5, "dedh": 1.5, "deedh": 1.5, "dhai": 2.5, "dhaai": 2.5, "dhaee": 2.5,
    # Urdu script
    "آدھا": 0.5, "آدھی": 0.5, "ایک": 1, "دو": 2, "تین": 3, "چار": 4, "پانچ": 5, "چھ": 6,
    "سات": 7, "آٹھ": 8, "نو": 9, "دس": 10, "گیارہ": 11, "بارہ": 12, "پندرہ": 15, "بیس": 20,
    "پچیس": 25, "تیس": 30, "چالیس": 40, "پچاس": 50, "سو": 100, "ڈیڑھ": 1.5, "ڈھائی": 2.5,
}

# Words that are numbers ONLY when followed by a unit or product. 'tin' is also
# a unit, 'no'/'so' are common English words, so they need context.
AMBIGUOUS_NUMBER_WORDS = {"tin", "no", "so", "sat", "che", "bis", "ath", "aat", "do", "ik"}

_NUMERIC = re.compile(r"^(\d+(?:\.\d+)?)(?:/(\d+(?:\.\d+)?))?$")
_MIXED_FRACTION = re.compile(r"^(\d+)\s+(\d+)/(\d+)$")

# '2kg', '5ltr', '10x' -> number glued to a unit
GLUED = re.compile(r"^(\d+(?:\.\d+)?)([^\d\s./].*)$")
# 'x2', 'x 2' -> multiplier
TIMES = re.compile(r"^[x×*](\d+(?:\.\d+)?)$")


_URDU_NUMBER_KEYS: dict[str, float] | None = None


def _urdu_number(token: str, fuzzy: bool = False) -> float | None:
    """'ٹین' -> 3, 'دھائی' -> 2.5: Urdu number words compared by sound."""
    global _URDU_NUMBER_KEYS
    from app.services.extraction.normalizer import has_urdu, urdu_key

    if not has_urdu(token):
        return None
    if _URDU_NUMBER_KEYS is None:
        _URDU_NUMBER_KEYS = {urdu_key(w): v for w, v in NUMBER_WORDS.items() if has_urdu(w)}
    key = urdu_key(token)
    if key in _URDU_NUMBER_KEYS:
        return _URDU_NUMBER_KEYS[key]
    if fuzzy and len(key) >= 3:  # 'پاچ' ~ 'پانچ', 'دیر' ~ 'ڈیڑھ' (only when a unit follows)
        from rapidfuzz import fuzz, process

        hit = process.extractOne(key, list(_URDU_NUMBER_KEYS), scorer=fuzz.ratio, score_cutoff=85)
        if hit:
            return _URDU_NUMBER_KEYS[hit[0]]
    return None


def parse_number(token: str, fuzzy: bool = False) -> float | None:
    """'2' -> 2, '1.5' -> 1.5, '1/2' -> 0.5, 'do' -> 2, 'پانچ' -> 5, 'cheeni' -> None."""
    token = token.strip().lower()
    if not token:
        return None
    m = _NUMERIC.match(token)
    if m:
        top = float(m.group(1))
        if m.group(2):
            bottom = float(m.group(2))
            return top / bottom if bottom else None
        return top
    m = TIMES.match(token)
    if m:
        return float(m.group(1))
    value = NUMBER_WORDS.get(token)
    return value if value is not None else _urdu_number(token, fuzzy)
