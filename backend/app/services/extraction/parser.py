"""Rule-based order parser.

Turns text like
    "2 ture cheeni, 5 kg aata aur 1 darjan anday"
into lines like
    (raw="2 ture cheeni", quantity=2, unit="tura", product_phrase="cheeni")

How it works, step by step:
1. Split the message into pieces at new lines, commas, 'aur', 'and', '&', '+'...
2. Inside each piece, find the quantity (digits or words like 'do', 'پانچ')
   and the unit (any spelling listed in app/data/units.json).
3. Whatever words are left (minus filler like 'chahiye', 'bhej do') are the
   product phrase. The catalogue matcher decides which product it is.
4. If one piece still holds two orders ("2 kg cheeni 3 kg chawal") it is split
   again at the second quantity.

We use simple rules (not a big AI model) because they are fast on a laptop,
easy to test and easy to explain. A model can be added later behind the same
`parse_order_text` function if it measurably helps.
"""

import re
from dataclasses import dataclass, field

from app.services.extraction.normalizer import normalize_text
from app.services.extraction.numbers import AMBIGUOUS_NUMBER_WORDS, GLUED, parse_number
from app.services.units.registry import UnitRegistry, get_unit_registry

# Words that separate two order lines.
SPLIT_WORDS = r"aur|or|and|phir|plus|نیز|اور|پھر"
SPLIT_PATTERN = re.compile(
    rf"\n|[,;،؛]|(?<!\d)\.(?!\d)|۔|\s&\s|\s\+\s|\s(?:{SPLIT_WORDS})\s", re.IGNORECASE
)

# Bullets / numbering at the start of a line: "1)", "2.", "-", "•"
BULLET = re.compile(r"^\s*(?:[-•*·▪➤>]+|\d{1,2}\s*[).:-](?!\d))\s*")

# Filler words that are not part of a product name.
FILLER = {
    "chahiye", "chahie", "chaiye", "chaye", "chahye", "chaheye", "chaahiye", "chahiyen",
    "bhej", "bhejo", "bhejdo", "bhejden", "bhejain", "bhijwa", "dena", "dedo", "de",
    "dein", "den", "do", "please", "plz", "pls", "kindly", "send", "need", "want", "i",
    "we", "me", "send", "mujhe", "humein", "hamein", "ka", "ki", "ke", "wala", "wali", "walay",
    "wale", "of", "the", "a", "an", "bhai", "sir", "jee", "ji", "order", "total", "sirf",
    "bas", "aur", "and", "or", "x", "×", "qty", "quantity", "waly", "waley", "walay", "waali",
    "wali", "aaj", "aj", "saman", "samaan", "list", "date", "tarikh", "rozana",
    "چاہیے", "چاہئے", "بھیج", "دیں", "دو-", "بھائی", "جی", "کا", "کی", "کے", "والا", "والی",
    "والے", "آج", "سامان", "تاریخ", "لسٹ",
}

# Words for money. "20 rupees waly" describes a pack size/price, it is not a quantity.
CURRENCY = {"rupees", "rupee", "rupay", "rupaye", "rupy", "rupees.", "rs", "rs.", "pkr",
            "روپے", "روپیہ", "روپ", "روپئے", "رپے", "رپئے", "روپیے", "rupaey", "rupy"}
_GLUED_CURRENCY = re.compile(r"^(?:rs\.?)(\d+)$|^(\d+)(?:rs|/-)$")


@dataclass
class ParsedLine:
    raw_phrase: str
    product_phrase: str
    quantity: float | None = None
    quantity_raw: str | None = None
    unit: str | None = None
    unit_raw: str | None = None
    variant: str | None = None  # e.g. "Rs 20 pack"
    notes: list[str] = field(default_factory=list)


@dataclass
class _Token:
    text: str
    kind: str  # number | unit | word | price
    value: float | None = None
    unit: str | None = None


def split_segments(text: str) -> list[str]:
    pieces = SPLIT_PATTERN.split(text)
    out = []
    for piece in pieces:
        piece = BULLET.sub("", piece or "").strip()
        if piece:
            out.append(piece)
    return out


def _tokenize(segment: str, units: UnitRegistry) -> list[_Token]:
    words = normalize_text(segment).replace(",", " ").split()
    tokens: list[_Token] = []
    i = 0
    while i < len(words):
        word = words[i]

        # Prices: "20 rupees", "rs 20", "rs20", "20/-"
        glued_price = _GLUED_CURRENCY.match(word)
        if glued_price:
            tokens.append(_Token(f"Rs {glued_price.group(1) or glued_price.group(2)}", "price"))
            i += 1
            continue
        if word in CURRENCY and i + 1 < len(words) and re.fullmatch(r"\d+(?:\.\d+)?", words[i + 1]):
            tokens.append(_Token(f"Rs {words[i + 1]}", "price"))
            i += 2
            continue
        if (
            i + 1 < len(words)
            and words[i + 1] in CURRENCY
            and (re.fullmatch(r"\d+(?:\.\d+)?", word) or parse_number(word) is not None)
        ):
            value = parse_number(word)
            shown = word if re.fullmatch(r"\d+(?:\.\d+)?", word) else f"{value:g}"
            tokens.append(_Token(f"Rs {shown}", "price"))
            i += 2
            continue

        # Mixed fractions like "1 1/2"
        if i + 1 < len(words) and re.fullmatch(r"\d+", word) and re.fullmatch(r"\d+/\d+", words[i + 1]):
            value = float(word) + (parse_number(words[i + 1]) or 0)
            tokens.append(_Token(f"{word} {words[i + 1]}", "number", value=value))
            i += 2
            continue

        # Multi-word units first (e.g. "کے جی")
        matched_unit = False
        for size in range(min(units.max_alias_words, len(words) - i), 1, -1):
            phrase = " ".join(words[i : i + size])
            code = units.lookup(phrase)
            if code:
                tokens.append(_Token(phrase, "unit", unit=code))
                i += size
                matched_unit = True
                break
        if matched_unit:
            continue

        number = parse_number(word)
        code = units.lookup_fuzzy(word)
        # Speech-to-text writes "two" as "to"/"too": "to dozen eggs". Only before a unit.
        if word in ("to", "too") and i + 1 < len(words) and units.lookup(words[i + 1]):
            number = 2.0
        # A misspelt Urdu number ('پاچ' for 'پانچ') is accepted only right before a unit,
        # so a product like 'بیسن' (besan) is never mistaken for 'بیس' (20).
        if number is None and code is None and i + 1 < len(words) and units.lookup_fuzzy(words[i + 1]):
            number = parse_number(word, fuzzy=True)
        if number is not None and word in AMBIGUOUS_NUMBER_WORDS:
            # Only a number if the next word is a unit or a product word, and
            # the previous token is not already a number.
            nxt = words[i + 1] if i + 1 < len(words) else None
            prev_is_number = bool(tokens) and tokens[-1].kind == "number"
            if nxt is None or prev_is_number or parse_number(nxt) is not None:
                number = None
        if number is not None:
            tokens.append(_Token(word, "number", value=number))
        elif code:
            tokens.append(_Token(word, "unit", unit=code))
        else:
            glued = GLUED.match(word)
            if glued and units.lookup(glued.group(2)):
                tokens.append(_Token(glued.group(1), "number", value=float(glued.group(1))))
                tokens.append(_Token(glued.group(2), "unit", unit=units.lookup(glued.group(2))))
            else:
                tokens.append(_Token(word, "word"))
        i += 1
    return tokens


def _split_multiple(tokens: list[_Token]) -> list[list[_Token]]:
    """'2 kg cheeni 3 kg chawal' -> two groups. 'cheeni 2 kg chawal 3 kg' -> two groups."""
    numbers = [i for i, t in enumerate(tokens) if t.kind == "number"]
    if len(numbers) < 2:
        return [tokens]
    groups: list[list[_Token]] = []
    if tokens[0].kind == "number":
        # number-first style: every new number starts a new line
        current: list[_Token] = []
        for t in tokens:
            if t.kind == "number" and any(x.kind == "word" for x in current):
                groups.append(current)
                current = []
            current.append(t)
        groups.append(current)
    else:
        # product-first style: a line ends after "number [unit]"
        current = []
        i = 0
        while i < len(tokens):
            t = tokens[i]
            current.append(t)
            if t.kind == "number":
                if i + 1 < len(tokens) and tokens[i + 1].kind == "unit":
                    current.append(tokens[i + 1])
                    i += 1
                groups.append(current)
                current = []
            i += 1
        if current:
            if groups and not any(x.kind in ("word", "number") for x in current):
                groups[-1].extend(current)
            else:
                groups.append(current)
    return [g for g in groups if g]


def _build_line(tokens: list[_Token]) -> ParsedLine | None:
    raw = " ".join(t.text for t in tokens)
    numbers = [t for t in tokens if t.kind == "number"]
    unit_tokens = [t for t in tokens if t.kind == "unit"]
    words = [t.text for t in tokens if t.kind == "word" and t.text not in FILLER]
    prices = [t.text for t in tokens if t.kind == "price"]

    line = ParsedLine(raw_phrase=raw, product_phrase=" ".join(words))
    if prices:
        line.variant = f"{prices[0]} pack"
    if numbers:
        line.quantity = numbers[0].value
        line.quantity_raw = numbers[0].text
        if len(numbers) > 1:
            line.notes.append("extra numbers: " + ", ".join(n.text for n in numbers[1:]))
    if unit_tokens:
        line.unit = unit_tokens[0].unit
        line.unit_raw = unit_tokens[0].text

    if not line.product_phrase and line.quantity is None:
        return None
    return line


def _join_wrapped(lines: list[ParsedLine]) -> list[ParsedLine]:
    """'do carton' + 'biscuits' -> one line. Happens when handwriting wraps onto the
    next line, or a speaker pauses between the quantity and the product."""
    out: list[ParsedLine] = []
    for line in lines:
        prev = out[-1] if out else None
        if (
            prev is not None
            and not prev.product_phrase
            and prev.quantity is not None
            and line.quantity is None
            and line.product_phrase
        ):
            prev.product_phrase = line.product_phrase
            prev.raw_phrase = f"{prev.raw_phrase} {line.raw_phrase}"
            prev.variant = prev.variant or line.variant
            continue
        out.append(line)
    return out


def parse_order_text(text: str, units: UnitRegistry | None = None) -> list[ParsedLine]:
    units = units or get_unit_registry()
    lines: list[ParsedLine] = []
    for segment in split_segments(text):
        tokens = _tokenize(segment, units)
        # "Please send 10 kg rice": leading filler words don't make it a product-first line.
        while tokens and tokens[0].kind == "word" and tokens[0].text in FILLER:
            tokens = tokens[1:]
        for group in _split_multiple(tokens):
            line = _build_line(group)
            if line:
                lines.append(line)
    return _join_wrapped(lines)
