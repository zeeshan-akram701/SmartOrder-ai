"""Every warning a draft line can have, with a friendly message.

'blocking' warnings stop the user from confirming until they fix the line.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class WarningInfo:
    code: str
    message: str
    blocking: bool


WARNINGS: dict[str, WarningInfo] = {
    w.code: w
    for w in [
        WarningInfo("product_match_required", "Choose which product this line is.", True),
        WarningInfo("product_not_found", "No catalogue product looks like this. Pick one or remove the line.", True),
        WarningInfo("quantity_missing", "How many? The quantity is missing.", True),
        WarningInfo("quantity_invalid", "Quantity must be more than zero.", True),
        WarningInfo("unit_missing", "Choose a unit (kg, tura, peti ...).", True),
        WarningInfo("unit_unknown", "This unit is not known. Choose one from the list.", True),
        WarningInfo("unit_assumed", "No unit was written, so the product's usual unit was used.", False),
        WarningInfo("unit_conversion_not_configured", "No rule converts this unit for this product, so it is kept as written.", False),
        WarningInfo("low_confidence_match", "Spelling was not exact. Check the product is right.", False),
        WarningInfo("extra_numbers", "The line had more than one number. Check the quantity.", False),
    ]
}


def describe(codes: list[str]) -> list[dict]:
    out = []
    for code in codes:
        info = WARNINGS.get(code) or WarningInfo(code, code.replace("_", " "), False)
        out.append({"code": info.code, "message": info.message, "blocking": info.blocking})
    return out


def has_blocking(codes: list[str]) -> bool:
    return any(WARNINGS.get(c, WarningInfo(c, "", False)).blocking for c in codes)
