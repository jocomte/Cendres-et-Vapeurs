"""E-commerce et troc. Miroir de database/mysql/schema.sql."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, func, true)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base, BigId


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("base_price > 0", name="base_price_positive"),
        CheckConstraint("price >= 0", name="price_positive"),
        CheckConstraint("previous_price >= 0", name="previous_price_positive"),
        CheckConstraint("stock >= 0", name="stock_positive"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    category: Mapped[str] = mapped_column(String(50), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))      # cours de référence
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))           # cours actuel (bourse du cuivre)
    previous_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))  # pour les flèches hausse/baisse
    stock: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ProductLike(Base):
    """Un seul « j'aime » par (utilisateur, produit) grâce à la clé primaire composite."""
    __tablename__ = "product_likes"

    user_id: Mapped[int] = mapped_column(BigId, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    product_id: Mapped[int] = mapped_column(BigId, ForeignKey("products.id", ondelete="CASCADE"),
                                            primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PriceHistory(Base):
    __tablename__ = "price_history"
    __table_args__ = (CheckConstraint("reason IN ('init','view','purchase','manual')", name="reason_valid"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    product_id: Mapped[int] = mapped_column(BigId, ForeignKey("products.id", ondelete="CASCADE"), index=True)
    old_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    new_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    reason: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Discount(Base):
    """Codes de remise : percent (pourcentage) ou fixed (montant fixe)."""
    __tablename__ = "discounts"
    __table_args__ = (
        CheckConstraint("discount_type IN ('percent','fixed')", name="type_valid"),
        CheckConstraint("value > 0", name="value_positive"),
        CheckConstraint("discount_type <> 'percent' OR value <= 100", name="percent_max_100"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    discount_type: Mapped[str] = mapped_column(String(10))
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    valid_from: Mapped[datetime | None] = mapped_column(DateTime)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime)
    max_uses: Mapped[int | None] = mapped_column(Integer)
    used_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Order(Base):
    """Commande. status='cart' = panier ; le numéro FAC-AAAA-NNNN est posé par un trigger MySQL."""
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("status IN ('cart','pending','paid','delivered','cancelled')", name="status_valid"),
        CheckConstraint("payment_method IN ('card_simulated','barter')", name="payment_valid"),
        CheckConstraint("total >= 0", name="total_positive"),
        CheckConstraint("discount_amount <= subtotal", name="discount_le_subtotal"),
        CheckConstraint("total = subtotal - discount_amount", name="total_consistent"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    number: Mapped[str | None] = mapped_column(String(20), unique=True)
    # RESTRICT : on ne supprime pas un utilisateur qui a des commandes (historique comptable)
    user_id: Mapped[int] = mapped_column(BigId, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    discount_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("discounts.id", ondelete="SET NULL"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, server_default="0")
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, server_default="0")
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(20), default="cart", server_default="cart", index=True)
    payment_method: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)


class OrderItem(Base):
    """Ligne de commande avec prix FIGÉ : le cours change, la facture jamais."""
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_positive"),
        UniqueConstraint("order_id", "product_id", name="uq_order_items_order_product"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigId, ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(BigId, ForeignKey("products.id", ondelete="RESTRICT"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class BarterTransaction(Base):
    __tablename__ = "barter_transactions"
    __table_args__ = (
        CheckConstraint("offered_quantity > 0", name="quantity_positive"),
        CheckConstraint("estimated_value >= 0", name="value_positive"),
        CheckConstraint("status IN ('proposed','accepted','refused')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigId, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("products.id", ondelete="SET NULL"))
    order_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("orders.id", ondelete="SET NULL"))
    offered_item: Mapped[str] = mapped_column(String(255))
    offered_quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default="proposed", server_default="proposed", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
