"""Import every model here so Alembic and the app can see all tables."""

from app.models.catalogue import CatalogueProduct, ProductAlias, UnitConversionRule
from app.models.order import DraftItem, IntegrationAttempt, OrderDraft, OrderRequest, ReviewEvent

__all__ = [
    "CatalogueProduct",
    "DraftItem",
    "IntegrationAttempt",
    "OrderDraft",
    "OrderRequest",
    "ProductAlias",
    "ReviewEvent",
    "UnitConversionRule",
]
