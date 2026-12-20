"""Product catalogue tables.

SmartOrder AI keeps a *local* catalogue for development. Later MaalHub will be
the real source of product IDs; `sku` is where that external ID will live.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow


class CatalogueProduct(Base):
    __tablename__ = "catalogue_products"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    canonical_name: Mapped[str] = mapped_column(String(200))
    name_urdu: Mapped[str | None] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(64), index=True)
    default_unit: Mapped[str] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    aliases: Mapped[list["ProductAlias"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class ProductAlias(Base):
    """Another name for a product: 'cheeni', 'چینی', 'chini' all mean Sugar."""

    __tablename__ = "product_aliases"
    __table_args__ = (UniqueConstraint("product_id", "alias_normalized"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("catalogue_products.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(200))
    alias_normalized: Mapped[str] = mapped_column(String(200), index=True)
    language: Mapped[str] = mapped_column(String(16))  # en | ur | roman-ur

    product: Mapped[CatalogueProduct] = relationship(back_populates="aliases")


class UnitConversionRule(Base):
    """A business rule such as '1 tura of sugar = 50 kg'.

    scope_type tells us who the rule applies to:
      - global:   every product (e.g. darjan -> 12 piece)
      - category: one category, e.g. tura -> 50 kg only for sugar and rice
      - product:  one product, e.g. a peti of cooking oil = 12 pouches
    The most specific rule wins (product > category > global).
    """

    __tablename__ = "unit_conversion_rules"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_unit: Mapped[str] = mapped_column(String(32), index=True)
    target_unit: Mapped[str] = mapped_column(String(32))
    multiplier: Mapped[float] = mapped_column(Float)
    scope_type: Mapped[str] = mapped_column(String(16))
    scope_category: Mapped[str | None] = mapped_column(String(64))
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("catalogue_products.id", ondelete="CASCADE")
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str | None] = mapped_column(String(300))
    extra: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
