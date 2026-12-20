"""Text clean-up shared by the parser and the catalogue matcher.

We never overwrite what the user typed. These helpers produce a *normalized
copy* that is easier for code to compare: lower case, one kind of space,
Urdu digits turned into 0-9, and a few Arabic letters that look the same as
Urdu letters made identical.
"""

import re
import unicodedata

URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

# Arabic letters that people often type instead of the Urdu ones.
LETTER_FIXES = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ه": "ہ", "ۀ": "ہ", "ة": "ہ"})

# Harakat / diacritics (zabar, zer, pesh ...) are dropped for matching.
DIACRITICS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06ed]")

# Punctuation that separates nothing useful inside a single line.
NOISE = re.compile(r"[\"'`!?()\[\]{}<>*_#=~|\\]")


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.translate(URDU_DIGITS).translate(LETTER_FIXES)
    text = DIACRITICS.sub("", text)
    text = text.replace("\u200c", " ").replace("\u200f", "").replace("\u200e", "")
    text = NOISE.sub(" ", text)
    return re.sub(r"[ \t]+", " ", text).strip().lower()


def normalize_phrase(text: str) -> str:
    """For product names: also turn '-', '.', ',' and '/' into spaces."""
    text = normalize_text(text)
    text = re.sub(r"[-.,/:;،]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Urdu letters that sound the same (or that speech/OCR mix up). Mapping each group
# to one letter gives a "sound key": سابن and صابن, میرچ and مرچ get the same key.
_URDU_SOUND = str.maketrans({
    "ٹ": "ت", "ط": "ت", "ڈ": "د", "ڑ": "ر", "ث": "س", "ص": "س", "ذ": "ز", "ض": "ز", "ظ": "ز",
    "ح": "ہ", "ھ": "ہ", "ۃ": "ہ", "ع": "ا", "آ": "ا", "أ": "ا", "إ": "ا", "ئ": "ی", "ے": "ی",
    "ى": "ی", "ي": "ی", "ؤ": "و", "ق": "ک", "ك": "ک", "ں": "ن",
})


def has_urdu(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06ff]", text))


def urdu_key(text: str) -> str:
    """Sound key for Urdu-script text (Latin text is returned unchanged)."""
    key = normalize_phrase(text).translate(_URDU_SOUND)
    key = re.sub(r"(.)\1+", r"\1", key)  # doubled letters
    return key.replace(" ", "")
