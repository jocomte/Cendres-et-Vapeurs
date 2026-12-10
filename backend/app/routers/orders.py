"""Commandes et factures (#11).

  POST /api/orders                     → valide le panier (remise + paiement simulé), 201 + commande
  GET  /api/orders                     → Utilisateur : ses commandes ; Éditeur+ : toutes (?scope=mine|all)
  GET  /api/orders/{ref}               → détail
  GET  /api/orders/{ref}/invoice       → facture HTML imprimable (?embed=true : intégrée au site)
  GET  /api/orders/{ref}/invoice.pdf   → facture PDF (téléchargement)
  PATCH /api/orders/{ref}/status       → livrer / annuler (Éditeur+) ; l'annulation remet le stock

{ref} = numéro de facture (FAC-2026-0001, utilisé par le front) ou identifiant numérique.
Les factures exigent le jeton dans l'en-tête Authorization, comme toute l'API : un jeton dans l'URL
(?token=…) finissait dans les journaux du serveur et l'historique du navigateur. Le front les charge
avec l'en-tête puis les affiche (HTML dans une iframe isolée, PDF en fichier téléchargé).
Une commande n'est visible que par son client ou un éditeur/administrateur (sinon 404 : on ne
révèle pas l'existence d'une commande d'autrui).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import ratelimit as rl
from app.core.deps import require_role
from app.core.roles import Role, role_of
from app.db.session import get_db
from app.models import BarterTransaction, Discount, Order, User
from app.services import invoice, journal, shop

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
    # Code promo : `discount_code` (front React) ou `code` (alias) ; sinon celui déjà appliqué au panier
    discount_code: str | None = Field(default=None, max_length=50)
    code: str | None = Field(default=None, max_length=50)
    items: list[CartLine] | None = Field(default=None, max_length=50)  # sinon : le panier serveur (/api/cart)
    card: CardIn | None = None
    barter: BarterIn | None = None

    @model_validator(mode="after")
    def _one_code(self):
        self.discount_code = (self.discount_code or self.code or "").strip() or None
        return self


def barter_brief(b: BarterTransaction) -> dict:
    return {"id": b.id, "offered_item": b.offered_item, "offered_quantity": b.offered_quantity,
            "estimated_value": float(b.estimated_value), "status": b.status,
            "created_at": b.created_at, "decided_at": b.decided_at}


def order_out(db: Session, order: Order) -> dict:
    """Commande au format du front (mappers.js → toOrder) : `items` = nombre d'articles,
    `client` = nom du client, `lines` = lignes réellement facturées."""
    lines = [{"product_id": p.id, "name": p.name, "category": p.category, "quantity": i.quantity,
              "unit_price": float(i.unit_price), "line_total": float(i.unit_price * i.quantity)}
             for i, p in shop.order_lines(db, order)]
    customer = db.get(User, order.user_id)
    discount = db.get(Discount, order.discount_id) if order.discount_id else None
    count = sum(line["quantity"] for line in lines)
    barter = db.scalar(select(BarterTransaction).where(BarterTransaction.order_id == order.id)
                       .order_by(BarterTransaction.id.desc()).limit(1))
    return {"id": order.id, "number": order.number, "status": order.status, "payment_method": order.payment_method,
            "created_at": order.created_at, "paid_at": order.paid_at, "delivered_at": order.delivered_at,
            "barter": barter_brief(barter) if barter else None,
            "client": customer.display_name if customer else "Citoyen effacé",
            "client_email": customer.email if customer else None,
            "items": count, "item_count": count, "lines": lines,
            "subtotal": float(order.subtotal), "discount_code": discount.code if discount else None,
            "discount_amount": float(order.discount_amount), "total": float(order.total)}


def _find_order(db: Session, ref: str) -> Order | None:
    if ref.isdigit():
        return db.get(Order, int(ref))
    return db.scalar(select(Order).where(Order.number == ref))


def _visible_order(db: Session, user: User, ref: str) -> Order:
    order = _find_order(db, ref)
    if order is None or order.status == "cart" or (order.user_id != user.id and role_of(user) < Role.EDITOR):
        raise HTTPException(404, "commande introuvable.")
    return order


@router.post("", status_code=201)
def create_order(body: CheckoutIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    # 10 commandes validées par heure et par compte (le paiement est simulé : rien d'autre ne freine)
    rl.ensure_allowed(rl.ORDER_USER, str(user.id), "trop de commandes")
    if body.discount_code:  # sinon on devinerait les codes promo en tentant de payer
        rl.enforce(rl.PROMO_USER, str(user.id), "trop de codes essayés")
    items = None
    if body.items:
        merged: dict[int, int] = {}
        for line in body.items:  # fusionne les doublons (même produit envoyé deux fois)
            merged[line.product_id] = merged.get(line.product_id, 0) + line.quantity
        items = list(merged.items())
    order = shop.checkout(db, user, body.payment_method, body.discount_code, items,
                          body.card.model_dump() if body.card else None,
                          body.barter.model_dump() if body.barter else None)
    rl.limiter.add(rl.ORDER_USER, str(user.id))
    verb = "a réglé" if order.status == "paid" else "a proposé un troc pour"
    journal.log(user.display_name, f"{verb} la commande {order.number} ({order.total} Cu).", "ok", user.id)
    return order_out(db, order)


@router.get("")
def list_orders(scope: str | None = Query(None, pattern=r"^(mine|all)$"),
                user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    """Sans `scope` : toutes les commandes pour un éditeur/admin (dashboard), les siennes sinon."""
    staff = role_of(user) >= Role.EDITOR
    if scope == "all" and not staff:
        raise HTTPException(403, "Réservé aux éditeurs et administrateurs.")
    query = select(Order).where(Order.status != "cart").order_by(Order.created_at.desc(), Order.id.desc())
    if scope == "mine" or not staff:
        query = query.where(Order.user_id == user.id)
    return [order_out(db, o) for o in db.scalars(query)]


@router.get("/{ref}")
def get_order(ref: str, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    return order_out(db, _visible_order(db, user, ref))


class StatusIn(BaseModel):
    status: str = Field(pattern=r"^(paid|delivered|cancelled)$")


STATUS_VERB = {"delivered": "a livré", "cancelled": "a annulé", "paid": "a encaissé"}


@router.patch("/{ref}/status")
def change_status(ref: str, body: StatusIn, staff: User = Depends(require_role(Role.EDITOR)),
                  db: Session = Depends(get_db)):
    """Dashboard : payée → livrée / annulée ; en attente → annulée. Annuler remet le stock en réserve."""
    order = shop.set_order_status(db, _visible_order(db, staff, ref), body.status)
    journal.log(staff.display_name, f"{STATUS_VERB[body.status]} la commande {order.number}.", "info", staff.id)
    return order_out(db, order)


_invoice_reader = require_role(Role.USER)  # jeton dans l'en-tête uniquement


def _invoice_data(db: Session, user: User, ref: str):
    order = _visible_order(db, user, ref)
    if order.status == "cancelled":
        raise HTTPException(409, "aucune facture pour une commande annulée.")
    customer = db.get(User, order.user_id)
    discount = db.get(Discount, order.discount_id) if order.discount_id else None
    return order, customer, shop.order_lines(db, order), discount.code if discount else None


@router.get("/{ref}/invoice", response_class=HTMLResponse)
def invoice_html(ref: str, embed: bool = Query(False), user: User = Depends(_invoice_reader),
                 db: Session = Depends(get_db)):
    """`?embed=true` : version intégrée dans la page Panier du site (sans fond ni bouton)."""
    return HTMLResponse(invoice.build_html(*_invoice_data(db, user, ref), embed=embed))


@router.get("/{ref}/invoice.pdf")
def invoice_pdf(ref: str, user: User = Depends(_invoice_reader), db: Session = Depends(get_db)):
    order, *rest = _invoice_data(db, user, ref)
    pdf = invoice.build_pdf(order, *rest)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{order.number}.pdf"'})
