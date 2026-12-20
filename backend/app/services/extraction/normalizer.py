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
