"""Loads the demo catalogue and unit rules into the database.

Run it with:   python -m app.seed.load
It is safe to run many times: existing products (same SKU) are updated, not duplicated.
"""

import json
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import CatalogueProduct, ProductAlias, UnitConversionRule
from app.services.extraction.normalizer import normalize_phrase

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def seed(db: Session) -> dict:
    catalogue = json.loads((DATA_DIR / "catalogue.json").read_text(encoding="utf-8"))
    units = json.loads((DATA_DIR / "units.json").read_text(encoding="utf-8"))

    by_sku: dict[str, CatalogueProduct] = {}
    for item in catalogue["products"]:
        product = db.scalar(select(CatalogueProduct).where(CatalogueProduct.sku == item["sku"]))
        if product is None:
            product = CatalogueProduct(sku=item["sku"])
            db.add(product)
        product.canonical_name = item["name"]
        product.name_urdu = item.get("name_urdu")
        product.category = item["category"]
        product.default_unit = item["default_unit"]
        product.active = True

        wanted: dict[str, tuple[str, str]] = {}
        for language, aliases in item["aliases"].items():
            for alias in aliases:
                wanted.setdefault(normalize_phrase(alias), (alias, language))
        product.aliases = [
            a for a in product.aliases if a.alias_normalized in wanted
        ]
        have = {a.alias_normalized for a in product.aliases}
        for norm, (alias, language) in wanted.items():
            if norm not in have:
                product.aliases.append(ProductAlias(alias=alias, alias_normalized=norm, language=language))
        by_sku[item["sku"]] = product
    db.flush()

    # Rules are fully replaced from the files each time.
    db.execute(delete(UnitConversionRule))
    for rule in units["rules"]:
        categories = rule.get("scope_categories") or [None]
        for category in categories:
            db.add(
                UnitConversionRule(
                    source_unit=rule["source_unit"],
                    target_unit=rule["target_unit"],
                    multiplier=rule["multiplier"],
                    scope_type=rule["scope_type"],
                    scope_category=category,
                    note=rule.get("note"),
                )
            )
    for item in catalogue["products"]:
        if item.get("peti"):
            db.add(
                UnitConversionRule(
                    source_unit="peti",
                    target_unit=item["default_unit"],
                    multiplier=item["peti"],
                    scope_type="product",
                    product_id=by_sku[item["sku"]].id,
                    note=f"1 peti of {item['name']} = {item['peti']} {item['default_unit']}",
                )
            )
    db.commit()
    return {
        "products": db.scalar(select(func.count()).select_from(CatalogueProduct)),
        "rules": db.scalar(select(func.count()).select_from(UnitConversionRule)),
    }


def seed_if_empty(db: Session) -> None:
    if not db.scalar(select(func.count()).select_from(CatalogueProduct)):
        seed(db)


if __name__ == "__main__":
    from app.db.session import get_sessionmaker

    with get_sessionmaker()() as session:
        print("Seeded:", seed(session))
