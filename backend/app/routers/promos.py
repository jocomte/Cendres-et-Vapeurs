"""Codes de remise.

  POST   /api/promos/validate  → aperçu de la remise AVANT de payer (Utilisateur+). Aucun effet de bord :
                                 le code n'est ni appliqué ni consommé, la vraie remise est recalculée à la commande.
  GET    /api/promos           → liste des codes avec leur état (Éditeur+)
  POST   /api/promos           → crée un code (Éditeur+)
  PATCH  /api/promos/{id}      → modifie / active / désactive un code (Éditeur+)
  DELETE /api/promos/{id}      → supprime un code jamais utilisé (Éditeur+) ; sinon 409 : on le désactive,
                                 pour que les factures passées gardent leur code.

Les codes ne sont jamais écrits dans le journal public (sinon tout le monde les lirait).
"""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import ratelimit as rl
from app.core.deps import require_role
from app.core.roles import Role
from app.db.session import get_db
from app.models import Discount, Order, User
from app.services import shop

router = APIRouter(prefix="/api/promos", tags=["promos"])

CODE_PATTERN = r"^[A-Za-z0-9_-]+$"


class ValidateIn(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    subtotal: Decimal | None = Field(default=None, ge=0, le=1_000_000)  # facultatif : sinon, sous-total du panier


class PromoIn(BaseModel):
    code: str = Field(min_length=2, max_length=50, pattern=CODE_PATTERN)
    discount_type: Literal["percent", "fixed"]
    value: Decimal = Field(gt=0, le=1_000_000)
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    max_uses: int | None = Field(default=None, ge=1, le=1_000_000)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class PromoPatch(BaseModel):
    """Champs facultatifs ; null efface une date ou le plafond d'utilisations."""
    discount_type: Literal["percent", "fixed"] | None = None
    value: Decimal | None = Field(default=None, gt=0, le=1_000_000)
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    max_uses: int | None = Field(default=None, ge=1, le=1_000_000)
    is_active: bool | None = None


def promo_state(d: Discount, now: datetime) -> str:
    if not d.is_active:
        return "inactive"
    if d.valid_from and now < d.valid_from:
        return "upcoming"
    if d.valid_until and now > d.valid_until:
        return "expired"
    if d.max_uses is not None and d.used_count >= d.max_uses:
        return "exhausted"
    return "active"


def promo_out(d: Discount) -> dict:
    return {"id": d.id, "code": d.code, "discount_type": d.discount_type, "value": float(d.value),
            "is_active": d.is_active, "valid_from": d.valid_from, "valid_until": d.valid_until,
            "max_uses": d.max_uses, "used_count": d.used_count, "state": promo_state(d, shop.utcnow())}


def _check_rules(discount_type: str, value: Decimal, valid_from, valid_until, max_uses, used_count: int) -> None:
    if discount_type == "percent" and value > 100:
        raise HTTPException(422, "une remise en pourcentage ne peut pas dépasser 100 %.")
    if valid_from and valid_until and valid_until <= valid_from:
        raise HTTPException(422, "la date de fin doit suivre la date de début.")
    if max_uses is not None and max_uses < used_count:
        raise HTTPException(422, f"ce code a déjà servi {used_count} fois : plafond trop bas.")


def _promo(db: Session, promo_id: int) -> Discount:
    discount = db.get(Discount, promo_id)
    if discount is None:
        raise HTTPException(404, "code promo introuvable.")
    return discount


@router.post("/validate")
def validate(body: ValidateIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    # Anti-devinette : 20 essais par compte toutes les 10 minutes (le code est revérifié au paiement)
    rl.enforce(rl.PROMO_USER, str(user.id), "trop de codes essayés")
    discount = shop.find_valid_discount(db, body.code)
    if body.subtotal is not None:
        subtotal = shop.money(body.subtotal)
    else:
        cart = shop.get_cart(db, user)
        shop.recalc_cart(db, cart)
        subtotal = cart.subtotal
    amount = shop.discount_amount(discount, subtotal)
    # discount_type : nom de colonne lu par le front (mappers.js) ; type : alias historique de l'API d'Ilija
    return {"valid": True, "code": discount.code, "discount_type": discount.discount_type,
            "type": discount.discount_type, "value": float(discount.value),
            "subtotal": float(subtotal), "discount_amount": float(amount), "total": float(subtotal - amount)}


# ---------------------------------------------------------------- gestion (Éditeur+)
@router.get("")
def list_promos(staff: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    return [promo_out(d) for d in db.scalars(select(Discount).order_by(Discount.created_at.desc(), Discount.id.desc()))]


@router.post("", status_code=201)
def create_promo(body: PromoIn, staff: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    if db.scalar(select(Discount.id).where(func.upper(Discount.code) == body.code)) is not None:
        raise HTTPException(409, "ce code existe déjà.")
    _check_rules(body.discount_type, body.value, body.valid_from, body.valid_until, body.max_uses, 0)
    discount = Discount(code=body.code, discount_type=body.discount_type, value=shop.money(body.value),
                        valid_from=body.valid_from, valid_until=body.valid_until, max_uses=body.max_uses,
                        is_active=body.is_active)
    db.add(discount)
    db.commit()
    db.refresh(discount)
    return promo_out(discount)


@router.patch("/{promo_id}")
def update_promo(promo_id: int, body: PromoPatch, staff: User = Depends(require_role(Role.EDITOR)),
                 db: Session = Depends(get_db)):
    discount = _promo(db, promo_id)
    changes = body.model_dump(exclude_unset=True)
    for field in ("discount_type", "value", "is_active"):  # ces champs ne peuvent pas valoir null
        if field in changes and changes[field] is None:
            raise HTTPException(422, f"« {field} » ne peut pas être vide.")
    merged = {"discount_type": discount.discount_type, "value": discount.value, "valid_from": discount.valid_from,
              "valid_until": discount.valid_until, "max_uses": discount.max_uses, **changes}
    _check_rules(merged["discount_type"], Decimal(merged["value"]), merged["valid_from"], merged["valid_until"],
                 merged["max_uses"], discount.used_count)
    for field, value in changes.items():
        setattr(discount, field, shop.money(value) if field == "value" else value)
    db.commit()
    db.refresh(discount)
    return promo_out(discount)


@router.delete("/{promo_id}", status_code=204)
def delete_promo(promo_id: int, staff: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    discount = _promo(db, promo_id)
    billed = db.scalar(select(func.count()).select_from(Order)
                       .where(Order.discount_id == discount.id, Order.status != "cart"))
    if discount.used_count or billed:
        raise HTTPException(409, "ce code figure sur des factures : désactivez-le plutôt que de le supprimer.")
    # paniers en cours qui l'avaient appliqué : on le retire proprement
    for cart in db.scalars(select(Order).where(Order.discount_id == discount.id)):
        cart.discount_id = None
    db.delete(discount)
    db.commit()
    return Response(status_code=204)
