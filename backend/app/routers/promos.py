"""POST /api/promos/validate : le front vérifie un code AVANT de payer (aperçu de la remise).
Aucun effet de bord : le code n'est ni appliqué ni consommé. La vraie remise est recalculée à la commande."""
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_role
from app.core.roles import Role
from app.db.session import get_db
from app.models import User
from app.services import shop

router = APIRouter(prefix="/api/promos", tags=["promos"])


class ValidateIn(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    subtotal: Decimal | None = Field(default=None, ge=0, le=1_000_000)  # facultatif : sinon, sous-total du panier


@router.post("/validate")
def validate(body: ValidateIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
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
