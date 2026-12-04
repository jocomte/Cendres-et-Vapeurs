"""Commandes et factures.

  POST /api/orders                    → valide le panier (remise + paiement simulé), 201 + commande
  GET  /api/orders                    → mes commandes (admin : ?scope=all pour toutes)
  GET  /api/orders/{id}               → détail
  GET  /api/orders/{id}/invoice       → facture HTML imprimable
  GET  /api/orders/{id}/invoice.pdf   → facture PDF (téléchargement)
Une commande n'est visible que par son propriétaire ou un administrateur (sinon 404, pas 403 : on ne
révèle pas l'existence d'une commande d'autrui).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_role
from app.core.roles import Role, role_of
from app.db.session import get_db
from app.models import Discount, Order, User
from app.routers.cart import order_out
from app.services import invoice, shop

router = APIRouter(prefix="/api/orders", tags=["orders"])


class CartLine(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=shop.MAX_QTY_PER_LINE)


class CardIn(BaseModel):
    number: str = Field(max_length=25)
    exp: str | None = Field(default=None, max_length=7)
    cvc: str | None = Field(default=None, max_length=4)


class BarterIn(BaseModel):
    offered_item: str = Field(min_length=1, max_length=255)
    offered_quantity: int = Field(default=1, ge=1, le=9999)
    estimated_value: float = Field(ge=0, le=1_000_000)


class CheckoutIn(BaseModel):
    payment_method: str = Field(default="card_simulated", pattern=r"^(card_simulated|barter)$")
    code: str | None = Field(default=None, max_length=50)   # code promo (sinon celui déjà appliqué au panier)
    items: list[CartLine] | None = None                       # facultatif : sinon le panier serveur
    card: CardIn | None = None
    barter: BarterIn | None = None


def _own_order(db: Session, user: User, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.status == "cart" or (order.user_id != user.id and role_of(user) < Role.ADMIN):
        raise HTTPException(404, "commande introuvable.")
    return order


@router.post("", status_code=201)
def create_order(body: CheckoutIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    items = None
    if body.items:
        merged: dict[int, int] = {}
        for line in body.items:  # fusionne les doublons (même produit envoyé deux fois)
            merged[line.product_id] = merged.get(line.product_id, 0) + line.quantity
        items = list(merged.items())
    order = shop.checkout(db, user, body.payment_method, body.code, items,
                          body.card.model_dump() if body.card else None,
                          body.barter.model_dump() if body.barter else None)
    return order_out(db, order)


@router.get("")
def list_orders(scope: str = Query("mine", pattern=r"^(mine|all)$"), user: User = Depends(require_role(Role.USER)),
                db: Session = Depends(get_db)):
    if scope == "all" and role_of(user) < Role.ADMIN:
        raise HTTPException(403, "Réservé aux administrateurs.")
    query = select(Order).where(Order.status != "cart").order_by(Order.id.desc())
    if scope == "mine":
        query = query.where(Order.user_id == user.id)
    return [order_out(db, o) for o in db.scalars(query)]


@router.get("/{order_id}")
def get_order(order_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    return order_out(db, _own_order(db, user, order_id))


def _invoice_data(db: Session, user: User, order_id: int):
    order = _own_order(db, user, order_id)
    if order.status == "cancelled":
        raise HTTPException(409, "aucune facture pour une commande annulée.")
    customer = db.get(User, order.user_id)
    discount = db.get(Discount, order.discount_id) if order.discount_id else None
    return order, customer, shop.order_lines(db, order), discount.code if discount else None


@router.get("/{order_id}/invoice", response_class=HTMLResponse)
def invoice_html(order_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    return HTMLResponse(invoice.build_html(*_invoice_data(db, user, order_id)))


@router.get("/{order_id}/invoice.pdf")
def invoice_pdf(order_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    order, *rest = _invoice_data(db, user, order_id)
    pdf = invoice.build_pdf(order, *rest)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{order.number}.pdf"'})
