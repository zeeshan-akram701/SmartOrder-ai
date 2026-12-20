"""Import every model here so Alembic and the app can see all tables."""

from app.models.catalogue import CatalogueProduct, ProductAlias, UnitConversionRule
from app.models.order import (
    DraftItem,
    InputAsset,
    IntegrationAttempt,
    OrderDraft,
    OrderRequest,
    ReviewEvent,
    Transcript,
)

__all__ = [
    "CatalogueProduct",
    "DraftItem",
    "InputAsset",
    "IntegrationAttempt",
    "OrderDraft",
    "OrderRequest",
    "ProductAlias",
    "ReviewEvent",
    "Transcript",
    "UnitConversionRule",
]
