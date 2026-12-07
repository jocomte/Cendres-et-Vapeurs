"""Routes boutique, panier, promotions, commandes et factures.

Cette API utilise exclusivement les tables de database/mysql/schema.sql et
le JWT déjà émis par server/main.py (sub = adresse e-mail).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from html import escape
from xml.sax.saxutils import escape as xml_escape

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import (Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer,
                        Numeric, SmallInteger, String, Text, UniqueConstraint, create_engine,
                        func, or_, select, update, Table as SATable, Column)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from sqlalchemy.engine import URL

from config import JWT_SECRET, MYSQL_DATABASE, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT, MYSQL_USER

router = APIRouter(tags=["boutique", "panier", "promotions", "commandes"])
CENT = Decimal("0.01")
MAX_QTY = 99
DECLINED_CARD = "4000000000000002"

# Même configuration que server/users.py, avec le driver SQLAlchemy PyMySQL.
DATABASE_URL = URL.create(
    "mysql+mysqlconnector", username=MYSQL_USER, password=MYSQL_PASSWORD,
    host=MYSQL_HOST, port=MYSQL_PORT, database=MYSQL_DATABASE,
    query={"charset": "utf8mb4"},
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    label: Mapped[str] = mapped_column(String(50))
    level: Mapped[int] = mapped_column(SmallInteger, unique=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    role: Mapped[Role] = relationship()


product_likes = SATable(
    "product_likes", Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime, nullable=False, server_default=func.current_timestamp()),
)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(Text, default="")
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    previous_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    stock: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Discount(Base):
    __tablename__ = "discounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    discount_type: Mapped[str] = mapped_column(String(10))
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime)
    max_uses: Mapped[int | None] = mapped_column(Integer)
    used_count: Mapped[int] = mapped_column(Integer, default=0)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str | None] = mapped_column(String(20), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    discount_id: Mapped[int | None] = mapped_column(ForeignKey("discounts.id"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="cart")
    payment_method: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class BarterTransaction(Base):
    __tablename__ = "barter_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"))
    offered_item: Mapped[str] = mapped_column(String(255))
    offered_quantity: Mapped[int] = mapped_column(Integer, default=1)
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default="proposed")


def get_db():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def current_shop_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "session expirée, reconnectez-vous.") from None
    email = payload.get("sub")
    user = db.scalar(select(User).where(User.email == email, User.is_active.is_(True))) if email else None
    if user is None:
        raise HTTPException(401, "compte introuvable ou désactivé.")
    return user


def optional_shop_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User | None:
    if not authorization.strip():
        return None
    return current_shop_user(authorization, db)


def require_user(user: User = Depends(current_shop_user)) -> User:
    if user.role.level < 1:
        raise HTTPException(403, "connectez-vous pour utiliser le panier.")
    return user


def require_editor(user: User = Depends(current_shop_user)) -> User:
    if user.role.level < 2:
        raise HTTPException(403, "accréditation insuffisante.")
    return user


def require_admin(user: User = Depends(current_shop_user)) -> User:
    if user.role.level < 3:
        raise HTTPException(403, "accréditation insuffisante.")
    return user


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_cart(db: Session, user: User) -> Order:
    cart = db.scalar(select(Order).where(Order.user_id == user.id, Order.status == "cart").order_by(Order.id).limit(1))
    if cart is None:
        cart = Order(user_id=user.id, status="cart", subtotal=0, discount_amount=0, total=0)
        db.add(cart)
        db.flush()
    return cart


def order_lines(db: Session, order: Order):
    return db.execute(select(OrderItem, Product).join(Product, Product.id == OrderItem.product_id)
                      .where(OrderItem.order_id == order.id).order_by(OrderItem.id)).all()


def recalc_cart(db: Session, cart: Order):
    subtotal = Decimal("0.00")
    for line, product in order_lines(db, cart):
        line.unit_price = product.price
        subtotal += money(product.price) * line.quantity
    discount = db.get(Discount, cart.discount_id) if cart.discount_id else None
    if discount:
        try:
            find_valid_discount(db, discount.code)
        except HTTPException:
            discount = None
            cart.discount_id = None
    amount = discount_amount(discount, subtotal)
    cart.subtotal, cart.discount_amount, cart.total = money(subtotal), amount, money(subtotal - amount)
    db.flush()


def discount_amount(discount: Discount | None, subtotal: Decimal) -> Decimal:
    if not discount or subtotal <= 0:
        return Decimal("0.00")
    amount = subtotal * money(discount.value) / Decimal(100) if discount.discount_type == "percent" else money(discount.value)
    return min(money(amount), money(subtotal))


def find_valid_discount(db: Session, code: str) -> Discount:
    discount = db.scalar(select(Discount).where(func.upper(Discount.code) == (code or "").strip().upper()))
    if not discount:
        raise HTTPException(404, "code de remise inconnu.")
    now = utcnow()
    if not discount.is_active:
        raise HTTPException(400, "ce code de remise n'est plus actif.")
    if discount.valid_from and now < discount.valid_from:
        raise HTTPException(400, "ce code de remise n'est pas encore valable.")
    if discount.valid_until and now > discount.valid_until:
        raise HTTPException(400, "ce code de remise est expiré.")
    if discount.max_uses is not None and discount.used_count >= discount.max_uses:
        raise HTTPException(400, "ce code de remise a atteint son nombre maximal d'utilisations.")
    return discount


def lines_out(db: Session, order: Order):
    return [{"id": line.id, "product_id": product.id, "name": product.name, "category": product.category,
             "quantity": line.quantity, "unit_price": float(line.unit_price),
             "line_total": float(money(line.unit_price) * line.quantity), "stock": product.stock}
            for line, product in order_lines(db, order)]


def order_out(db: Session, order: Order):
    discount = db.get(Discount, order.discount_id) if order.discount_id else None
    items = lines_out(db, order)
    customer = db.get(User, order.user_id)
    return {"id": order.id, "number": order.number, "status": order.status,
            "payment_method": order.payment_method, "items": items,
            "items_count": sum(x["quantity"] for x in items), "subtotal": float(order.subtotal),
            "discount": ({"code": discount.code, "discount_type": discount.discount_type,
                          "type": discount.discount_type, "value": float(discount.value),
                          "amount": float(order.discount_amount)} if discount else None),
            "discount_amount": float(order.discount_amount), "total": float(order.total),
            "created_at": order.created_at, "paid_at": order.paid_at,
            "client": customer.display_name if customer else ""}


class ItemIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=MAX_QTY)

class QuantityIn(BaseModel):
    quantity: int = Field(ge=0, le=MAX_QTY)

class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=50)

class PromoIn(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    subtotal: Decimal | None = Field(default=None, ge=0)

class CardIn(BaseModel):
    number: str = Field(max_length=25)
    exp: str | None = Field(default=None, max_length=7)
    cvc: str | None = Field(default=None, max_length=4)

class BarterIn(BaseModel):
    offered_item: str = Field(min_length=1, max_length=255)
    offered_quantity: int = Field(default=1, ge=1, le=9999)
    estimated_value: Decimal = Field(ge=0, le=1000000)

class CheckoutIn(BaseModel):
    payment_method: str = Field(default="card_simulated", pattern=r"^(card_simulated|barter)$")
    code: str | None = Field(default=None, max_length=50)
    discount_code: str | None = Field(default=None, max_length=50)
    items: list[ItemIn] | None = None
    card: CardIn | None = None
    barter: BarterIn | None = None


def add_cart_line(db: Session, cart: Order, product_id: int, quantity: int):
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "produit introuvable.")
    if quantity > product.stock:
        raise HTTPException(409, f"stock insuffisant pour « {product.name} » (reste {product.stock}).")
    line = db.scalar(select(OrderItem).where(OrderItem.order_id == cart.id, OrderItem.product_id == product_id))
    new_quantity = (line.quantity if line else 0) + quantity
    if new_quantity > MAX_QTY or new_quantity > product.stock:
        raise HTTPException(409, f"quantité ou stock insuffisant pour « {product.name} ».")
    if line:
        line.quantity = new_quantity
    else:
        db.add(OrderItem(order_id=cart.id, product_id=product_id, quantity=quantity, unit_price=product.price))
    db.flush()
    recalc_cart(db, cart)


def luhn_ok(number: str) -> bool:
    total = 0
    for i, char in enumerate(reversed(number)):
        digit = int(char)
        if i % 2:
            digit = digit * 2 - 9 if digit * 2 > 9 else digit * 2
        total += digit
    return total % 10 == 0


def simulate_payment(card: CardIn | None):
    # La page front fournit la carte de test. Aucune donnée n'est conservée.
    if card is None:
        return
    number = re.sub(r"[\s-]", "", card.number)
    if not number.isdigit() or not 13 <= len(number) <= 19 or not luhn_ok(number):
        raise HTTPException(422, "numéro de carte invalide.")
    if number == DECLINED_CARD:
        raise HTTPException(402, "paiement refusé par la banque (simulation).")


def checkout(db: Session, user: User, body: CheckoutIn) -> Order:
    cart = get_cart(db, user)
    try:
        # Le panier local du front est transmis comme identifiants + quantités uniquement.
        if body.items is not None:
            for line, _ in order_lines(db, cart):
                db.delete(line)
            cart.discount_id = None
            db.flush()
            merged: dict[int, int] = {}
            for line in body.items:
                merged[line.product_id] = merged.get(line.product_id, 0) + line.quantity
            for product_id, quantity in merged.items():
                add_cart_line(db, cart, product_id, quantity - 0) if quantity > 0 else None
                # add_cart_line fusionne une ligne existante ; elles ont été supprimées ci-dessus.
                line = db.scalar(select(OrderItem).where(OrderItem.order_id == cart.id, OrderItem.product_id == product_id))
                if line:
                    line.quantity = quantity
            db.flush()
        lines = order_lines(db, cart)
        if not lines:
            raise HTTPException(400, "le panier est vide.")
        code = body.discount_code or body.code
        if code:
            cart.discount_id = find_valid_discount(db, code).id
        discount = db.get(Discount, cart.discount_id) if cart.discount_id else None
        if discount:
            discount = find_valid_discount(db, discount.code)
        if body.payment_method == "barter":
            if not body.barter:
                raise HTTPException(422, "offre de troc requise.")
        else:
            simulate_payment(body.card)
        subtotal = Decimal("0.00")
        for line, product in lines:
            line.unit_price = product.price
            subtotal += money(product.price) * line.quantity
            result = db.execute(update(Product).where(Product.id == product.id, Product.stock >= line.quantity)
                                .values(stock=Product.stock - line.quantity))
            if result.rowcount != 1:
                raise HTTPException(409, f"stock insuffisant pour « {product.name} ».")
        if discount:
            result = db.execute(update(Discount).where(Discount.id == discount.id,
                or_(Discount.max_uses.is_(None), Discount.used_count < Discount.max_uses))
                .values(used_count=Discount.used_count + 1))
            if result.rowcount != 1:
                raise HTTPException(400, "ce code de remise a atteint son nombre maximal d'utilisations.")
        amount = discount_amount(discount, subtotal)
        cart.subtotal, cart.discount_amount, cart.total = money(subtotal), amount, money(subtotal - amount)
        cart.payment_method = body.payment_method
        cart.status = "pending" if body.payment_method == "barter" else "paid"
        cart.paid_at = None if body.payment_method == "barter" else utcnow()
        db.flush()
        if not cart.number:
            cart.number = f"FAC-{utcnow().year}-{cart.id:04d}"
        if body.payment_method == "barter":
            offer = body.barter
            db.add(BarterTransaction(user_id=user.id, order_id=cart.id, offered_item=offer.offered_item,
                                     offered_quantity=offer.offered_quantity, estimated_value=money(offer.estimated_value),
                                     status="proposed"))
        db.commit()
        db.refresh(cart)
        return cart
    except Exception:
        db.rollback()
        raise


# ----------------------------- Produits (endpoints attendus par le front)
@router.get("/api/products")
def list_products(user: User | None = Depends(optional_shop_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.id)).all()
    likes = dict(db.execute(select(product_likes.c.product_id, func.count()).select_from(product_likes)
                            .group_by(product_likes.c.product_id)).all())
    mine = set(db.scalars(select(product_likes.c.product_id).where(product_likes.c.user_id == user.id)).all()) if user else set()
    rows = sorted(rows, key=lambda p: -likes.get(p.id, 0))  # pression populaire ; à égalité, ordre des id
    return [product_out(p, likes.get(p.id, 0), p.id in mine) for p in rows]


def product_out(p: Product, likes=0, liked=False):
    return {"id": p.id, "name": p.name, "category": p.category, "description": p.description,
            "base_price": float(p.base_price), "price": float(p.price), "previous_price": float(p.previous_price),
            "stock": p.stock, "likes": likes, "liked": liked}

@router.get("/api/products/{product_id}")
def get_product(product_id: int, user: User | None = Depends(optional_shop_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p or not p.is_active:
        raise HTTPException(404, "produit introuvable.")
    likes = db.scalar(select(func.count()).select_from(product_likes).where(product_likes.c.product_id == p.id)) or 0
    liked = bool(user and db.scalar(select(product_likes.c.user_id).where(product_likes.c.user_id == user.id,
                                                                       product_likes.c.product_id == p.id)) is not None)
    return product_out(p, likes, liked)

@router.post("/api/products/{product_id}/like")
def like_product(product_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p or not p.is_active: raise HTTPException(404, "produit introuvable.")
    db.execute(product_likes.insert().prefix_with("IGNORE").values(user_id=user.id, product_id=product_id))
    db.commit()  # vote enregistré AVANT de répondre : le prochain GET le voit forcément
    return get_product(product_id, user, db)

@router.delete("/api/products/{product_id}/like")
def unlike_product(product_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    db.execute(product_likes.delete().where(product_likes.c.user_id == user.id, product_likes.c.product_id == product_id))
    db.commit()
    return get_product(product_id, user, db)

@router.patch("/api/products/{product_id}")
def update_product(product_id: int, body: dict, user: User = Depends(require_editor), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p: raise HTTPException(404, "produit introuvable.")
    if "stock" in body:
        if not isinstance(body["stock"], int) or body["stock"] < 0: raise HTTPException(422, "stock invalide.")
        p.stock = body["stock"]
    if "price" in body:
        price = money(body["price"])
        if price < 0: raise HTTPException(422, "prix invalide.")
        p.previous_price, p.price = p.price, price
    return product_out(p)


# --------------------------------------------- Panier
@router.get("/api/cart")
def get_cart_route(user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user); recalc_cart(db, cart); return order_out(db, cart)

@router.post("/api/cart/items", status_code=201)
def add_cart_route(body: ItemIn, user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user); add_cart_line(db, cart, body.product_id, body.quantity); return order_out(db, cart)

@router.patch("/api/cart/items/{product_id}")
def quantity_route(product_id: int, body: QuantityIn, user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user)
    line = db.scalar(select(OrderItem).where(OrderItem.order_id == cart.id, OrderItem.product_id == product_id))
    if not line: raise HTTPException(404, "ce produit n'est pas dans le panier.")
    if body.quantity == 0: db.delete(line)
    else:
        p = db.get(Product, product_id)
        if not p or body.quantity > p.stock: raise HTTPException(409, "stock insuffisant.")
        line.quantity = body.quantity
    recalc_cart(db, cart); return order_out(db, cart)

@router.delete("/api/cart/items/{product_id}")
def remove_cart_route(product_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user)
    line = db.scalar(select(OrderItem).where(OrderItem.order_id == cart.id, OrderItem.product_id == product_id))
    if not line: raise HTTPException(404, "ce produit n'est pas dans le panier.")
    db.delete(line); recalc_cart(db, cart); return order_out(db, cart)

@router.delete("/api/cart")
def clear_cart_route(user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user)
    for line, _ in order_lines(db, cart): db.delete(line)
    cart.discount_id = None; recalc_cart(db, cart); return order_out(db, cart)

@router.post("/api/cart/discount")
def apply_cart_discount(body: CodeIn, user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user); cart.discount_id = find_valid_discount(db, body.code).id
    recalc_cart(db, cart); return order_out(db, cart)

@router.delete("/api/cart/discount")
def remove_cart_discount(user: User = Depends(require_user), db: Session = Depends(get_db)):
    cart = get_cart(db, user); cart.discount_id = None; recalc_cart(db, cart); return order_out(db, cart)


# --------------------------------------------- Promotions
@router.post("/api/promos/validate")
def validate_promo(body: PromoIn, user: User = Depends(require_user), db: Session = Depends(get_db)):
    discount = find_valid_discount(db, body.code)
    if body.subtotal is not None:
        subtotal = money(body.subtotal)
    else:
        cart = get_cart(db, user); recalc_cart(db, cart); subtotal = money(cart.subtotal)
    amount = discount_amount(discount, subtotal)
    return {"valid": True, "code": discount.code, "discount_type": discount.discount_type,
            "type": discount.discount_type, "value": float(discount.value), "subtotal": float(subtotal),
            "discount_amount": float(amount), "total": float(subtotal - amount)}


# --------------------------------------------- Commandes et factures
@router.post("/api/orders", status_code=201)
def create_order(body: CheckoutIn, user: User = Depends(require_user), db: Session = Depends(get_db)):
    order = checkout(db, user, body)
    return order_out(db, order)

@router.get("/api/orders")
def list_orders(scope: str = Query("mine", pattern=r"^(mine|all)$"), user: User = Depends(require_user), db: Session = Depends(get_db)):
    if scope == "all" and user.role.level < 3: raise HTTPException(403, "réservé aux administrateurs.")
    query = select(Order).where(Order.status != "cart").order_by(Order.id.desc())
    if scope == "mine": query = query.where(Order.user_id == user.id)
    return [order_out(db, o) for o in db.scalars(query).all()]


def own_order(db: Session, user: User, order_ref: str) -> Order:
    query = select(Order).where(or_(Order.number == order_ref, Order.id == (int(order_ref) if order_ref.isdigit() else -1)))
    order = db.scalar(query)
    if order is None or order.status == "cart" or (order.user_id != user.id and user.role.level < 3):
        raise HTTPException(404, "commande introuvable.")
    return order

@router.get("/api/orders/{order_ref}")
def get_order(order_ref: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    return order_out(db, own_order(db, user, order_ref))


def invoice_data(db: Session, user: User, order_ref: str):
    order = own_order(db, user, order_ref)
    if order.status == "cancelled": raise HTTPException(409, "aucune facture pour une commande annulée.")
    customer = db.get(User, order.user_id)
    discount = db.get(Discount, order.discount_id) if order.discount_id else None
    return order, customer, order_lines(db, order), discount.code if discount else None


def eur(value) -> str:
    return f"{Decimal(value):,.2f}".replace(",", " ").replace(".", ",") + " Cu"

def invoice_html_content(order, customer, lines, discount_code):
    rows = "".join(f"<tr><td>{escape(p.name)}</td><td>{i.quantity}</td><td>{eur(i.unit_price)}</td><td>{eur(i.unit_price * i.quantity)}</td></tr>" for i,p in lines)
    disc = f"<tr><td colspan='3'>Remise ({escape(discount_code or '')})</td><td>- {eur(order.discount_amount)}</td></tr>" if order.discount_amount else ""
    return f"""<!doctype html><html lang='fr'><head><meta charset='utf-8'><title>Facture {escape(order.number or '')}</title><style>body{{font-family:Arial,sans-serif;max-width:850px;margin:40px auto;color:#222}}header{{display:flex;justify-content:space-between;border-bottom:2px solid;padding-bottom:20px}}table{{width:100%;border-collapse:collapse;margin-top:30px}}td,th{{padding:10px;border-bottom:1px solid #ddd;text-align:right}}td:first-child,th:first-child{{text-align:left}}tfoot{{font-weight:bold}}button{{padding:10px 18px;margin-top:25px}}@media print{{button{{display:none}}}}</style></head><body><header><div><h1>CENDRES &amp; VAPEUR</h1>Comptoir de la zone franche</div><div><h2>FACTURE</h2>{escape(order.number or '')}<br>{(order.paid_at or order.created_at).strftime('%d/%m/%Y')}</div></header><p>Client : {escape(customer.display_name)} ({escape(customer.email)})</p><p>Paiement : {escape(order.payment_method or '—')} — Statut : {escape(order.status)}</p><table><thead><tr><th>Produit</th><th>Qté</th><th>Prix unitaire</th><th>Total</th></tr></thead><tbody>{rows}</tbody><tfoot><tr><td colspan='3'>Sous-total</td><td>{eur(order.subtotal)}</td></tr>{disc}<tr><td colspan='3'>TOTAL</td><td>{eur(order.total)}</td></tr></tfoot></table><button onclick='window.print()'>Imprimer / enregistrer en PDF</button></body></html>"""

@router.get("/api/orders/{order_ref}/invoice", response_class=HTMLResponse)
def invoice_html(order_ref: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    return HTMLResponse(invoice_html_content(*invoice_data(db, user, order_ref)))

@router.get("/api/orders/{order_ref}/invoice.pdf")
def invoice_pdf(order_ref: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    order, customer, lines, discount_code = invoice_data(db, user, order_ref)
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, title=f"Facture {order.number}")
    styles = getSampleStyleSheet(); cell = ParagraphStyle("cell", parent=styles["Normal"], fontSize=9)
    para = lambda value: Paragraph(xml_escape(str(value)), cell)
    story = [Paragraph("CENDRES &amp; VAPEUR", styles["Title"]), Paragraph(f"Facture {order.number}", styles["Heading2"]),
             para(f"Client : {customer.display_name} ({customer.email})"), Spacer(1, 8*mm)]
    data = [["Produit", "Qté", "Prix unitaire", "Total"]]
    data += [[para(p.name), i.quantity, eur(i.unit_price), eur(i.unit_price*i.quantity)] for i,p in lines]
    data += [["", "", "Sous-total", eur(order.subtotal)]]
    if order.discount_amount: data += [["", "", f"Remise ({discount_code})", f"- {eur(order.discount_amount)}"]]
    data += [["", "", "TOTAL", eur(order.total)]]
    table = Table(data, colWidths=[82*mm, 18*mm, 38*mm, 38*mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#333333")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
                               ("ALIGN",(1,0),(-1,-1),"RIGHT"),("GRID",(0,0),(-1,-1),0.25,colors.lightgrey),
                               ("FONTNAME",(0,-1),(-1,-1),"Helvetica-Bold")]))
    story.append(table); doc.build(story)
    return Response(buffer.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{order.number}.pdf"'})
