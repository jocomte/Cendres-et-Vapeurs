"""Bourse du cuivre (consigne PDF), reprise de server/shop.py (mamad) :
  - consulter un produit fait monter son cours de 1 à 4 % ;
  - l'acheter le fait monter de 4 % ;
  - l'offre le fait redescendre doucement vers son cours de base (« dérive du marché »).
Chaque variation volontaire est inscrite dans price_history."""
import random
import time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import PriceHistory, Product
from app.services.shop import money

PURCHASE_RISE = Decimal("0.04")
DRIFT_EVERY_SECONDS = 4
_last_drift = 0.0


def view_rise() -> Decimal:
    return Decimal(str(random.uniform(0.01, 0.04)))


def bump(db: Session, product: Product, pct: Decimal, reason: str) -> None:
    """Fait monter le cours d'un produit (sans commit : l'appelant valide sa transaction)."""
    old = money(product.price)
    new = money(old * (1 + pct))
    set_price(db, product, new, reason, old=old)


def set_price(db: Session, product: Product, new: Decimal, reason: str, old: Decimal | None = None) -> None:
    old = money(product.price) if old is None else old
    product.previous_price, product.price = old, money(new)
    db.add(PriceHistory(product_id=product.id, old_price=old, new_price=product.price, reason=reason))


def market_drift(db: Session, force: bool = False) -> None:
    """Toutes les 4 s au plus, 2 produits au hasard se rapprochent de leur cours de base
    (calcul « paresseux », déclenché par la lecture du catalogue). Pas d'historique : c'est du bruit."""
    global _last_drift
    if not force and time.time() - _last_drift < DRIFT_EVERY_SECONDS:
        return
    _last_drift = time.time()
    products = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(func.random()).limit(2))
    for p in products:
        base, price = Decimal(p.base_price), Decimal(p.price)
        noise = Decimal(str(random.uniform(-0.55, 0.45))) * Decimal("0.03") * base
        new = max(base * Decimal("0.6"), price + (base - price) * Decimal("0.06") + noise)
        p.previous_price, p.price = price, money(new)
    db.commit()
