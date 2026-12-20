"""Pure functions that turn parsed text into draft lines and re-check edited lines.

No database code here, so these are easy to unit-test.
"""

import uuid
from dataclasses import dataclass, field

from app.services.extraction.parser import ParsedLine
from app.services.matching.matcher import CatalogueEntry, CatalogueMatcher
from app.services.units.converter import Rule, convert
from app.services.units.registry import UnitRegistry

HIGH_CONFIDENCE = 95.0


@dataclass
class LineData:
    raw_phrase: str | None
    product_phrase: str | None
    product_id: uuid.UUID | None
    match_status: str
    confidence: float | None
    candidates: list[dict]
    quantity_original: float | None
    unit_original: str | None
    unit_raw: str | None
    quantity_normalized: float | None = None
    unit_normalized: str | None = None
    note: str | None = None
    rate: float | None = None
    source: str = "ai"
    warnings: list[str] = field(default_factory=list)


def apply_rules(
    line: LineData,
    product: CatalogueEntry | None,
    units: UnitRegistry,
    rules: list[Rule],
    extra_warnings: list[str] | None = None,
) -> LineData:
    """(Re)compute normalized quantity and warnings for one line."""
    warnings = list(extra_warnings or [])

    if line.product_id is None:
        warnings.append("product_match_required" if line.candidates else "product_not_found")
    if line.quantity_original is None:
        warnings.append("quantity_missing")
    elif line.quantity_original <= 0:
        warnings.append("quantity_invalid")
    if not line.unit_original:
        warnings.append("unit_missing")
    elif not units.is_known(line.unit_original):
        warnings.append("unit_unknown")

    conv = convert(
        line.quantity_original if (line.quantity_original or 0) > 0 else None,
        line.unit_original if units.is_known(line.unit_original) else None,
        product.product_id if product else None,
        product.category if product else None,
        rules,
        units.base_units,
    )
    line.quantity_normalized, line.unit_normalized = conv.quantity, conv.unit
    if conv.missing_rule and product is not None:
        warnings.append("unit_conversion_not_configured")

    line.warnings = list(dict.fromkeys(warnings))  # keep order, drop duplicates
    return line


def line_from_parsed(
    parsed: ParsedLine, matcher: CatalogueMatcher, units: UnitRegistry, rules: list[Rule]
) -> LineData:
    result = matcher.match(parsed.product_phrase)
    product = result.product
    extra: list[str] = []

    unit = parsed.unit
    if unit is None and product is not None and parsed.quantity is not None:
        unit = product.default_unit
        extra.append("unit_assumed")
    if result.status == "matched" and (result.confidence or 0) < HIGH_CONFIDENCE:
        extra.append("low_confidence_match")
    if parsed.notes:
        extra.append("extra_numbers")

    line = LineData(
        raw_phrase=parsed.raw_phrase,
        product_phrase=parsed.product_phrase or None,
        product_id=product.product_id if product else None,
        match_status=result.status,
        confidence=result.confidence,
        candidates=[
            {"product_id": str(c.product_id), "name": c.name, "name_urdu": c.name_urdu,
             "score": c.score, "reason": c.reason}
            for c in result.candidates
        ],
        quantity_original=parsed.quantity,
        unit_original=unit,
        unit_raw=parsed.unit_raw,
        note=parsed.variant,
    )
    return apply_rules(line, product, units, rules, extra)
