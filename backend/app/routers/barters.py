"""Transactions de troc (#18) — Éditeur+ uniquement.

  GET  /api/barters                → propositions de troc (?status=proposed|accepted|refused), récentes d'abord
  POST /api/barters/{id}/accept    → la commande liée passe en « payée »
  POST /api/barters/{id}/refuse    → la commande liée est annulée (stock et code promo rendus)

Un troc naît au paiement (POST /api/orders avec payment_method = "barter") : la commande reste
« en attente » tant qu'un éditeur ou un administrateur n'a pas tranché, et au plus 48 h : passé ce
délai, le troc est refusé d'office et le stock rendu. Un compte a au plus 2 trocs en attente.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_role
from app.core.roles import Role
from app.db.session import get_db
from app.models import BarterTransaction, Order, User
from app.routers.orders import barter_brief
from app.services import journal, shop

router = APIRouter(prefix="/api/barters", tags=["barters"])


def barter_out(db: Session, b: BarterTransaction) -> dict:
    order = db.get(Order, b.order_id) if b.order_id else None
    citizen = db.get(User, b.user_id)
    return {**barter_brief(b), "client": citizen.display_name if citizen else "Citoyen effacé",
            "order_number": order.number if order else None, "order_status": order.status if order else None,
            "order_total": float(order.total) if order else None}


def _barter(db: Session, barter_id: int) -> BarterTransaction:
    barter = db.get(BarterTransaction, barter_id)
    if barter is None:
        raise HTTPException(404, "troc introuvable.")
    return barter


@router.get("")
def list_barters(status: str | None = Query(None, pattern=r"^(proposed|accepted|refused)$"),
                 staff: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    shop.expire_stale_barters(db, force=True)  # le dashboard voit toujours l'état exact
    query = select(BarterTransaction).order_by(BarterTransaction.created_at.desc(), BarterTransaction.id.desc())
    if status:
        query = query.where(BarterTransaction.status == status)
    return [barter_out(db, b) for b in db.scalars(query)]


def _decide(barter_id: int, accept: bool, staff: User, db: Session) -> dict:
    barter = shop.decide_barter(db, _barter(db, barter_id), accept)
    out = barter_out(db, barter)
    verb = "a accepté" if accept else "a refusé"
    journal.log(staff.display_name, f"{verb} le troc de la commande {out['order_number']} "
                                    f"({barter.offered_quantity} × {barter.offered_item}).",
                "ok" if accept else "info", staff.id)
    return out


@router.post("/{barter_id}/accept")
def accept_barter(barter_id: int, staff: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    return _decide(barter_id, True, staff, db)


@router.post("/{barter_id}/refuse")
def refuse_barter(barter_id: int, staff: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    return _decide(barter_id, False, staff, db)
