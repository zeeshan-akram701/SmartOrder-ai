"""Fixes common handwriting-OCR mistakes using words we know.

OCR on handwriting often:
  - reads a handwritten '2' as 'a' or 'α', '1' as 'I' or 'l', '5' as 'S', '4' as 'u' or 'y'
  - glues words together ('akilocheeni')
  - gets one or two letters wrong ('kausas' for 'kausar', 'peh' for 'peti')

We know the words that can appear in an order (product aliases, unit spellings,
number words), so we nudge each word to the closest known word when it is very
similar. The original OCR text is always kept and shown to the user.
"""

import re

from rapidfuzz import fuzz, process

# Line-start characters that are really digits in handwriting.
DIGIT_LOOKALIKES = {
    "a": "2", "α": "2", "d": "2", "z": "2", "Z": "2", "ə": "2",
    "I": "1", "l": "1", "|": "1", "i": "1", "!": "1",
    "S": "5", "s": "5", "$": "5",
    "u": "4", "y": "4", "Y": "4", "h": "4",
    "lo": "10", "Io": "10", "IO": "10", "lO": "10", "1o": "10", "1O": "10",
    "O": "0", "o": "0",
}


# Letters handwriting OCR confuses with each other. Comparing words after mapping
# each group to one letter makes 'tuso' == 'tura' and 'kausas' == 'kausar'.
_CONFUSABLE = str.maketrans({"s": "r", "x": "r", "8": "r", "o": "a", "α": "a", "e": "a",
                              "l": "i", "1": "i", "|": "i", "j": "i", "y": "i",
                              "n": "m", "h": "n", "c": "k", "q": "g"})


def _shape(word: str) -> str:
    w = word.lower().replace("ti", "h").replace("rn", "m").replace("cl", "d")
    return w.translate(_CONFUSABLE)


_SHAPE_CACHE: dict[int, dict[str, str]] = {}


def _shapes(vocab: set[str]) -> dict[str, str]:
    key = id(vocab)
    if key not in _SHAPE_CACHE:
        table: dict[str, str] = {}
        priority = getattr(vocab, "priority", set())
        for w in sorted(vocab, key=lambda w: (w not in priority, len(w), w)):
            table.setdefault(_shape(w), w)
        _SHAPE_CACHE[key] = table
    return _SHAPE_CACHE[key]


def _is_known_word(word: str, vocab: set[str]) -> bool:
    return word.lower() in vocab


class Vocabulary(set):
    """A set of known words. `priority` words (units, numbers) win spelling ties,
    so 'peh' becomes the unit 'peti' rather than the product word 'pati'."""

    priority: set[str]


def build_vocabulary(phrases: list[str], priority: list[str] | None = None) -> Vocabulary:
    words = Vocabulary()
    words.priority = set()
    for phrase in list(phrases) + list(priority or []):
        for w in re.split(r"[\s.,/()-]+", phrase.lower()):
            if len(w) >= 2 and not w.isdigit():
                words.add(w)
    for phrase in priority or []:
        words.priority.update(w for w in re.split(r"[\s.,/()-]+", phrase.lower()) if len(w) >= 2)
    return words


def _fix_leading_number(tokens: list[str], vocab: set[str]) -> list[str]:
    """'a kilo cheeni' -> '2 kilo cheeni'. Only at the start of a line, and only
    when the next word is a known word (so we don't break real words)."""
    if len(tokens) < 2:
        return tokens
    first, nxt = tokens[0], tokens[1]
    if first in DIGIT_LOOKALIKES and not first.isdigit():
        if _is_known_word(nxt, vocab) or _close_match(nxt, vocab):
            return [DIGIT_LOOKALIKES[first], *tokens[1:]]
    # glued: 'akilo' -> '2 kilo', 'Iboaidaal' -> '1 boaidaal'
    if first[:1] in DIGIT_LOOKALIKES and len(first) > 2 and not first[:1].isdigit():
        rest = first[1:]
        if _is_known_word(rest, vocab):
            return [DIGIT_LOOKALIKES[first[:1]], rest, *tokens[1:]]
    return tokens


def _close_match(word: str, vocab: set[str]) -> str | None:
    """Closest known word, or None. Short words need a stricter match, because a
    wrong guess (pai -> pani instead of patti) is worse than no guess."""
    if len(word) < 3 or word.isdigit():
        return None
    shapes = _shapes(vocab)
    shaped = _shape(word)
    if shaped in shapes:  # same word once handwriting confusions are ignored
        return shapes[shaped]
    if len(word) < 4:
        return None
    cutoff = 85 if len(word) == 4 else 80
    long_words = [w for w in vocab if len(w) >= 4]  # never fuzz into 'che', 'do', 'tin'...
    hit = process.extractOne(word.lower(), long_words, scorer=fuzz.ratio, score_cutoff=cutoff)
    if hit:
        return hit[0]
    if len(word) >= 5:
        hit = process.extractOne(shaped, list(shapes), scorer=fuzz.ratio, score_cutoff=85)
        if hit:
            return shapes[hit[0]]
    return None


def _split_glued(word: str, vocab: set[str]) -> list[str] | None:
    """'akilocheeni' -> ['a', 'kilo', 'cheeni'] using known words (exact pieces only)."""
    w = word.lower()
    n = len(w)
    if n < 6:
        return None
    shapes = _shapes(vocab)
    # best[j] = (cost, pieces) for w[:j]; a fuzzy (shape) piece costs more than an exact one
    best: list[tuple[float, list[str]] | None] = [None] * (n + 1)
    best[0] = (0.0, [])
    for i in range(n):
        if best[i] is None:
            continue
        for j in range(i + 1, n + 1):
            piece = w[i:j]
            if piece in vocab or piece.isdigit():
                word_out, cost = piece, 1.0
            elif i == 0 and piece in DIGIT_LOOKALIKES:
                word_out, cost = piece, 1.0
            elif len(piece) >= 3 and _shape(piece) in shapes:
                word_out, cost = shapes[_shape(piece)], 1.5
            else:
                continue
            cand = (best[i][0] + cost, best[i][1] + [word_out])
            if best[j] is None or cand[0] < best[j][0]:
                best[j] = cand
    if best[n] is None:
        return None
    parts = best[n][1]
    return parts if len(parts) > 1 else None


def correct_line(line: str, vocab: set[str]) -> str:
    # One OCR line = one order line, so commas and dashes inside it are just noise.
    line = re.sub(r"[·•,;\-_]", " ", line).strip(" .")
    tokens = [t for t in re.split(r"[\s.]+", line) if t]
    out: list[str] = []
    for tok in tokens:
        if _is_known_word(tok, vocab) or tok.isdigit():
            out.append(tok)
            continue
        split = _split_glued(tok, vocab)
        if split:
            out.extend(split)
            continue
        out.append(tok)
    fixed = []
    for idx, tok in enumerate(out):
        if tok.isdigit() or _is_known_word(tok, vocab) or (idx == 0 and tok in DIGIT_LOOKALIKES):
            fixed.append(tok)
        else:
            fixed.append(_close_match(tok, vocab) or tok)
    fixed = _fix_leading_number(fixed, vocab)
    # 'I', 'l', '|', 'α' at the start of an order line are almost always '1' or '2'.
    if len(fixed) > 1 and fixed[0] in {"I", "l", "|", "α", "lo", "Io"}:
        fixed[0] = DIGIT_LOOKALIKES[fixed[0]]
    return " ".join(fixed)


_URDU = re.compile(r"[\u0600-\u06ff]")


def _urdu_match(word: str, vocab: set[str]) -> str | None:
    """Closest known Urdu word. Handwriting models often get one letter wrong
    ('پندہ' for 'پندرہ', 'مسود' for 'مسور'), so 1 edit is allowed (2 for long words).
    Only a single clear winner is used: a wrong guess is worse than no guess."""
    from rapidfuzz.distance import Levenshtein

    if len(word) < 3 or word in vocab:
        return None
    limit = 1 if len(word) <= 5 else 2
    best: list[tuple[int, int, str]] = []
    priority = getattr(vocab, "priority", set())
    for w in vocab:
        if not _URDU.search(w) or abs(len(w) - len(word)) > limit:
            continue
        # changing the length (a lost or extra letter) only into long unit/number words:
        # 'پندہ' -> 'پندرہ' is safe, 'ایکس' -> 'ایک' is not
        if len(w) != len(word) and (w not in priority or len(w) < 5):
            continue
        d = Levenshtein.distance(word, w, score_cutoff=limit)
        if d <= limit:
            best.append((d, 0 if w in priority else 1, w))
    if not best:
        return None
    best.sort()
    if len(best) > 1 and best[1][:2] == best[0][:2]:
        return None  # two equally good guesses: leave it for the person to fix
    return best[0][2]


def correct_urdu_line(line: str, vocab: set[str]) -> str:
    """Urdu line: nudge each unknown word to a known word, or split two glued words."""
    line = re.sub(r"(\d)(?=[\u0600-\u06ff])|(?<=[\u0600-\u06ff])(\d)", lambda m: (m.group(1) or "") + " " + (m.group(2) or ""), line)
    out = []
    for tok in line.split():
        if tok in vocab or not _URDU.search(tok) or any(c.isdigit() for c in tok):
            out.append(tok)
            continue
        exact = next(([tok[:i], tok[i:]] for i in range(2, len(tok) - 1)
                      if tok[:i] in vocab and tok[i:] in vocab), None)
        if exact:  # 'دودرجن' -> 'دو درجن'
            out.extend(exact)
            continue
        hit = _urdu_match(tok, vocab)
        if hit:
            out.append(hit)
            continue
        split = None
        for i in range(2, len(tok) - 1):  # 'کلودال' -> 'کلو دال'
            a, b = tok[:i], tok[i:]
            fa = a if a in vocab else _urdu_match(a, vocab)
            fb = b if b in vocab else _urdu_match(b, vocab)
            if fa and fb and (a in vocab or b in vocab):
                split = [fa, fb]
                break
        out.extend(split or [tok])
    return " ".join(out)


def correct_text(text: str, vocab: set[str]) -> str:
    """Correct every line (Latin and Urdu script)."""
    lines = []
    for line in text.splitlines():
        if _URDU.search(line):
            lines.append(correct_urdu_line(line.strip(), vocab))
        else:
            fixed = correct_line(line, vocab)
            if fixed:
                lines.append(fixed)
    return "\n".join(lines)
