"""Reads the catalogue and unit rules from the database into plain objects."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import CatalogueProduct, ProductAlias, UnitConversionRule
from app.services.extraction.normalizer import normalize_phrase
from app.services.matching.matcher import CatalogueEntry
from app.services.units.converter import Rule


def load_entries(db: Session) -> list[CatalogueEntry]:
    products = db.scalars(
        select(CatalogueProduct)
        .where(CatalogueProduct.active.is_(True))
        .options(selectinload(CatalogueProduct.aliases))
        .order_by(CatalogueProduct.sku)
    ).all()
    return [
        CatalogueEntry(
            product_id=p.id,
            sku=p.sku,
            name=p.canonical_name,
            name_urdu=p.name_urdu,
            category=p.category,
            default_unit=p.default_unit,
            aliases=tuple(
                {a.alias_normalized for a in p.aliases}
                | {normalize_phrase(p.canonical_name)}
                | ({normalize_phrase(p.name_urdu)} if p.name_urdu else set())
            ),
        )
        for p in products
    ]


def load_rules(db: Session) -> list[Rule]:
    rows = db.scalars(select(UnitConversionRule).where(UnitConversionRule.enabled.is_(True))).all()
    return [
        Rule(
            source_unit=r.source_unit,
            target_unit=r.target_unit,
            multiplier=r.multiplier,
            scope_type=r.scope_type,
            scope_category=r.scope_category,
            product_id=r.product_id,
            note=r.note,
        )
        for r in rows
    ]


def search_products(db: Session, q: str | None, limit: int = 50) -> list[CatalogueProduct]:
    stmt = select(CatalogueProduct).where(CatalogueProduct.active.is_(True))
    if q:
        needle = f"%{normalize_phrase(q)}%"
        alias_hit = select(ProductAlias.product_id).where(ProductAlias.alias_normalized.like(needle))
        stmt = stmt.where(
            or_(
                CatalogueProduct.canonical_name.ilike(f"%{q.strip()}%"),
                CatalogueProduct.name_urdu.like(f"%{q.strip()}%"),
                CatalogueProduct.id.in_(alias_hit),
            )
        )
    return list(db.scalars(stmt.order_by(CatalogueProduct.canonical_name).limit(limit)).all())


def get_product(db: Session, product_id: uuid.UUID) -> CatalogueProduct | None:
    return db.get(CatalogueProduct, product_id)
