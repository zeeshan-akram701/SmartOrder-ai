"""Finds which catalogue product a phrase like 'cheeni' or 'چینی' means.

Scoring for one phrase against one alias (0-100):
  100  the phrase IS the alias            ('cheeni' vs 'cheeni')
   92  the phrase contains the alias      ('achi cheeni' contains 'cheeni')
   88  the alias contains the phrase      ('chawal' is part of 'sela chawal')
 0-99  otherwise, spelling similarity     ('cheni' vs 'cheeni' ~ 91)

A product's score is its best alias score. We pick a product automatically
only when it scores high AND clearly beats the next product. Otherwise the
user chooses from the candidates. This is the "uncertainty is visible" rule.
"""

import uuid
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from app.services.extraction.normalizer import has_urdu, normalize_phrase, urdu_key


@dataclass(frozen=True)
class CatalogueEntry:
    product_id: uuid.UUID
    sku: str
    name: str
    name_urdu: str | None
    category: str
    default_unit: str
    aliases: tuple[str, ...]  # already normalized


@dataclass
class Candidate:
    product_id: uuid.UUID
    name: str
    name_urdu: str | None
    score: float
    reason: str


@dataclass
class MatchResult:
    status: str  # matched | ambiguous | unmatched
    product: CatalogueEntry | None
    confidence: float | None
    candidates: list[Candidate] = field(default_factory=list)


def _score(phrase: str, alias: str) -> tuple[float, str]:
    if phrase == alias:
        return 100.0, f"exact name '{alias}'"
    p_tokens, a_tokens = set(phrase.split()), set(alias.split())
    if a_tokens and a_tokens <= p_tokens:
        return 92.0, f"contains '{alias}'"
    if p_tokens and p_tokens <= a_tokens:
        return 88.0, f"part of '{alias}'"
    similarity = max(fuzz.ratio(phrase, alias), fuzz.token_sort_ratio(phrase, alias))
    if has_urdu(phrase) and has_urdu(alias):
        pk, ak = urdu_key(phrase), urdu_key(alias)
        if pk == ak:
            return 95.0, f"sounds like '{alias}'"
        similarity = max(similarity, fuzz.ratio(pk, ak) - 3)  # small penalty: key match is looser
    return round(similarity, 1), f"similar to '{alias}'"


class CatalogueMatcher:
    def __init__(
        self,
        entries: list[CatalogueEntry],
        auto_accept_score: float = 85.0,
        min_margin: float = 8.0,
        candidate_min_score: float = 60.0,
        max_candidates: int = 4,
    ) -> None:
        self.entries = entries
        self.by_id = {e.product_id: e for e in entries}
        self.auto_accept_score = auto_accept_score
        self.min_margin = min_margin
        self.candidate_min_score = candidate_min_score
        self.max_candidates = max_candidates

    def match(self, phrase: str) -> MatchResult:
        phrase = normalize_phrase(phrase)
        if not phrase:
            return MatchResult("unmatched", None, None)

        scored: list[Candidate] = []
        for entry in self.entries:
            best, reason = 0.0, ""
            for alias in entry.aliases:
                s, r = _score(phrase, alias)
                if s > best:
                    best, reason = s, r
            if best >= self.candidate_min_score:
                scored.append(Candidate(entry.product_id, entry.name, entry.name_urdu, best, reason))

        scored.sort(key=lambda c: c.score, reverse=True)
        candidates = scored[: self.max_candidates]
        if not candidates:
            return MatchResult("unmatched", None, None, [])

        top = candidates[0]
        runner_up = candidates[1].score if len(candidates) > 1 else 0.0
        if top.score >= self.auto_accept_score and top.score - runner_up >= self.min_margin:
            return MatchResult("matched", self.by_id[top.product_id], top.score, candidates)
        return MatchResult("ambiguous", None, top.score, candidates)
