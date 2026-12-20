"""Turns '2 ture' of sugar into 100 kg, but only when a rule allows it.

Rules are plain data (from the unit_conversion_rules table). The most specific
rule wins: a rule for this exact product, then one for its category, then a
global rule. If no rule fits, we do NOT guess: the normalized value stays empty
and the original '2 tura' is kept.
"""

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    source_unit: str
    target_unit: str
    multiplier: float
    scope_type: str  # global | category | product
    scope_category: str | None = None
    product_id: uuid.UUID | None = None
    note: str | None = None


@dataclass(frozen=True)
class Conversion:
    quantity: float | None
    unit: str | None
    rule: Rule | None
    # True when the unit has rules for *other* products but none for this one,
    # e.g. 'tura' of flour. The UI shows a gentle warning in that case.
    missing_rule: bool = False


_SCOPE_RANK = {"product": 0, "category": 1, "global": 2}


def find_rule(
    unit: str, product_id: uuid.UUID | None, category: str | None, rules: list[Rule]
) -> Rule | None:
    matching = []
    for rule in rules:
        if rule.source_unit != unit:
            continue
        if rule.scope_type == "global":
            matching.append(rule)
        elif rule.scope_type == "category" and category and rule.scope_category == category:
            matching.append(rule)
        elif rule.scope_type == "product" and product_id and rule.product_id == product_id:
            matching.append(rule)
    if not matching:
        return None
    return min(matching, key=lambda r: _SCOPE_RANK.get(r.scope_type, 9))


def _clean(value: float) -> float:
    return round(value, 3)


def convert(
    quantity: float | None,
    unit: str | None,
    product_id: uuid.UUID | None,
    category: str | None,
    rules: list[Rule],
    base_units: set[str],
) -> Conversion:
    if quantity is None or unit is None:
        return Conversion(None, None, None)
    if unit in base_units:
        return Conversion(_clean(quantity), unit, None)
    rule = find_rule(unit, product_id, category, rules)
    if rule is None:
        has_other_rules = any(r.source_unit == unit for r in rules)
        return Conversion(None, None, None, missing_rule=has_other_rules)
    return Conversion(_clean(quantity * rule.multiplier), rule.target_unit, rule)
