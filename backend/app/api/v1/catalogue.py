from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.catalogue import search_products
from app.schemas.order import ProductOut, UnitOut
from app.services.units.registry import get_unit_registry

router = APIRouter(tags=["catalogue"])


@router.get("/catalogue/products", response_model=list[ProductOut])
def list_products(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict]:
    return [
        {"id": p.id, "sku": p.sku, "name": p.canonical_name, "name_urdu": p.name_urdu,
         "category": p.category, "default_unit": p.default_unit}
        for p in search_products(db, q, limit)
    ]


@router.get("/units", response_model=list[UnitOut])
def list_units() -> list[dict]:
    return [{"code": u.code, "label": u.label, "label_ur": u.label_ur}
            for u in get_unit_registry().units.values()]
