"""Panier (commande au statut 'cart'). Réservé aux utilisateurs connectés.

  GET    /api/cart                     → contenu + totaux
  POST   /api/cart/items               → {product_id, quantity}  ajoute (les quantités s'additionnent)
  PATCH  /api/cart/items/{product_id}  → {quantity}              fixe la quantité (0 = retire la ligne)
  DELETE /api/cart/items/{product_id}  → retire la ligne
  DELETE /api/cart                     → vide le panier
  POST   /api/cart/discount            → {code}                  applique un code promo
  DELETE /api/cart/discount            → retire le code promo
"""
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core import ratelimit as rl
from app.core.deps import require_role
from app.core.roles import Role
from app.db.session import get_db
from app.models import Discount, Order, User
from app.services import shop

router = APIRouter(prefix="/api/cart", tags=["cart"])


class ItemIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=shop.MAX_QTY_PER_LINE)


class QuantityIn(BaseModel):
    quantity: int = Field(ge=0, le=shop.MAX_QTY_PER_LINE)


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=50)


def f(value) -> float:
    return float(Decimal(value))


def discount_out(db: Session, order: Order) -> dict | None:
    d = db.get(Discount, order.discount_id) if order.discount_id else None
    if d is None:
        return None
    return {"code": d.code, "type": d.discount_type, "value": f(d.value), "amount": f(order.discount_amount)}


def order_out(db: Session, order: Order) -> dict:
    items = [{"product_id": p.id, "name": p.name, "category": p.category, "quantity": i.quantity,
              "unit_price": f(i.unit_price), "line_total": f(i.unit_price * i.quantity), "stock": p.stock}
             for i, p in shop.order_lines(db, order)]
    return {"id": order.id, "number": order.number, "status": order.status,
            "payment_method": order.payment_method, "items": items,
            "item_count": sum(i["quantity"] for i in items),
            "subtotal": f(order.subtotal), "discount": discount_out(db, order),
            "discount_amount": f(order.discount_amount), "total": f(order.total),
            "created_at": order.created_at, "paid_at": order.paid_at}


@router.get("")
def get_cart(user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    cart = shop.get_cart(db, user)
    shop.recalc_cart(db, cart)  # prix/remises à jour
    return order_out(db, cart)


@router.post("/items", status_code=201)
def add_item(body: ItemIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    cart = shop.get_cart(db, user)
    shop.add_item(db, cart, body.product_id, body.quantity)
    return order_out(db, cart)


@router.patch("/items/{product_id}")
def set_quantity(product_id: int, body: QuantityIn, user: User = Depends(require_role(Role.USER)),
                 db: Session = Depends(get_db)):
    cart = shop.get_cart(db, user)
    shop.set_quantity(db, cart, product_id, body.quantity)
    return order_out(db, cart)


@router.delete("/items/{product_id}")
def remove_item(product_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    cart = shop.get_cart(db, user)
    shop.remove_item(db, cart, product_id)
    return order_out(db, cart)


@router.delete("")
def clear_cart(user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    cart = shop.get_cart(db, user)
    shop.clear_cart(db, cart)
    return order_out(db, cart)


@router.post("/discount")
def apply_discount(body: CodeIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    # Même compteur que /api/promos/validate : 20 codes essayés par compte toutes les 10 minutes
    rl.enforce(rl.PROMO_USER, str(user.id), "trop de codes essayés")
    cart = shop.get_cart(db, user)
    shop.apply_discount(db, cart, body.code)
    return order_out(db, cart)


@router.delete("/discount")
def remove_discount(user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    cart = shop.get_cart(db, user)
    shop.remove_discount(db, cart)
    return order_out(db, cart)
