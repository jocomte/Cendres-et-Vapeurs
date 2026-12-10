"""Logique métier du panier, des remises et de la validation de commande.

Règle d'or : TOUT est recalculé côté serveur à partir de la base (prix, stock, remise).
Le front n'envoie que des identifiants, des quantités et un code : jamais un montant.
"""
import re
import time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models import BarterTransaction, Discount, Order, OrderItem, Product, User

CENT = Decimal("0.01")
MAX_QTY_PER_LINE = 99
DECLINED_TEST_CARD = "4000000000000002"  # carte de test : paiement toujours refusé

# Troc : la commande réserve le stock tant qu'un éditeur n'a pas tranché. Sans limites, un seul compte
# pouvait vider la boutique en enchaînant les propositions. D'où un plafond et une expiration.
MAX_PENDING_BARTERS = 2                  # trocs en attente par compte
MAX_BARTER_UNITS = 20                    # articles au total dans une commande payée en troc
BARTER_TTL = timedelta(hours=48)         # au-delà, le troc est refusé d'office et le stock rendu
EXPIRY_CHECK_EVERY = 60                  # secondes entre deux recherches de trocs expirés
# Le paiement est simulé : acheter ne coûte rien. Sans plafond, un seul compte vidait la boutique
# (50 lignes × 99 articles par commande, sans limite de commandes). Les commandes annulées ne comptent pas.
MAX_UNITS_PER_ORDER = 30                 # articles au total dans une commande
MAX_UNITS_PER_DAY = 60                   # articles commandés par compte sur 24 h glissantes
_last_expiry_check = 0.0


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # colonnes DateTime naïves, en UTC


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


# ----------------------------------------------------------------------------- panier
def get_cart(db: Session, user: User, create: bool = True) -> Order | None:
    cart = db.scalar(select(Order).where(Order.user_id == user.id, Order.status == "cart")
                     .order_by(Order.id).limit(1))
    if cart is None and create:
        cart = Order(user_id=user.id, status="cart")
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def order_lines(db: Session, order: Order) -> list[tuple[OrderItem, Product]]:
    rows = db.execute(select(OrderItem, Product).join(Product, Product.id == OrderItem.product_id)
                      .where(OrderItem.order_id == order.id).order_by(OrderItem.id)).all()
    return [(i, p) for i, p in rows]


def _active_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "produit introuvable.")
    return product


def _line(db: Session, cart: Order, product_id: int) -> OrderItem | None:
    return db.scalar(select(OrderItem).where(OrderItem.order_id == cart.id, OrderItem.product_id == product_id))


def _check_stock(product: Product, quantity: int) -> None:
    if quantity > MAX_QTY_PER_LINE:
        raise HTTPException(400, f"quantité maximale par produit : {MAX_QTY_PER_LINE}.")
    if quantity > product.stock:
        raise HTTPException(409, f"stock insuffisant pour « {product.name} » (reste {product.stock}).")


def add_item(db: Session, cart: Order, product_id: int, quantity: int) -> None:
    """Ajoute au panier ; si le produit y est déjà, les quantités s'additionnent."""
    product = _active_product(db, product_id)
    line = _line(db, cart, product_id)
    new_qty = (line.quantity if line else 0) + quantity
    _check_stock(product, new_qty)
    if line:
        line.quantity = new_qty
    else:
        db.add(OrderItem(order_id=cart.id, product_id=product_id, quantity=new_qty, unit_price=product.price))
    db.flush()
    recalc_cart(db, cart)


def set_quantity(db: Session, cart: Order, product_id: int, quantity: int) -> None:
    line = _line(db, cart, product_id)
    if line is None:
        raise HTTPException(404, "ce produit n'est pas dans le panier.")
    if quantity <= 0:  # quantité 0 = retrait de la ligne
        db.delete(line)
    else:
        _check_stock(_active_product(db, product_id), quantity)
        line.quantity = quantity
    db.flush()
    recalc_cart(db, cart)


def remove_item(db: Session, cart: Order, product_id: int) -> None:
    line = _line(db, cart, product_id)
    if line is None:
        raise HTTPException(404, "ce produit n'est pas dans le panier.")
    db.delete(line)
    db.flush()
    recalc_cart(db, cart)


def clear_cart(db: Session, cart: Order) -> None:
    for line, _ in order_lines(db, cart):
        db.delete(line)
    cart.discount_id = None
    db.flush()
    recalc_cart(db, cart)


# ----------------------------------------------------------------------------- remises
def discount_amount(discount: Discount | None, subtotal: Decimal) -> Decimal:
    """Montant de la remise, plafonné au sous-total (le total ne peut jamais être négatif)."""
    if discount is None or subtotal <= 0:
        return Decimal("0.00")
    if discount.discount_type == "percent":
        amount = subtotal * Decimal(discount.value) / Decimal(100)
    else:
        amount = Decimal(discount.value)
    return min(money(amount), money(subtotal))


def find_valid_discount(db: Session, code: str) -> Discount:
    """Valide un code : existence, actif, fenêtre de dates, nombre d'utilisations."""
    code = (code or "").strip().upper()
    discount = db.scalar(select(Discount).where(func.upper(Discount.code) == code)) if code else None
    if discount is None:
        raise HTTPException(404, "code promo inconnu.")
    now = utcnow()
    if not discount.is_active:
        raise HTTPException(400, "ce code promo n'est plus actif.")
    if discount.valid_from and now < discount.valid_from:
        raise HTTPException(400, "ce code promo n'est pas encore valable.")
    if discount.valid_until and now > discount.valid_until:
        raise HTTPException(400, "ce code promo est expiré.")
    if discount.max_uses is not None and discount.used_count >= discount.max_uses:
        raise HTTPException(400, "ce code promo a atteint son nombre maximal d'utilisations.")
    return discount


def apply_discount(db: Session, cart: Order, code: str) -> Discount:
    discount = find_valid_discount(db, code)
    cart.discount_id = discount.id
    recalc_cart(db, cart)
    return discount


def remove_discount(db: Session, cart: Order) -> None:
    cart.discount_id = None
    recalc_cart(db, cart)


def recalc_cart(db: Session, cart: Order) -> None:
    """Un panier suit le cours actuel des produits ; remise ré-évaluée (un code expiré saute)."""
    subtotal = Decimal("0.00")
    for line, product in order_lines(db, cart):
        line.unit_price = product.price
        subtotal += money(product.price) * line.quantity
    discount = db.get(Discount, cart.discount_id) if cart.discount_id else None
    if discount is not None:
        try:
            find_valid_discount(db, discount.code)
        except HTTPException:
            discount, cart.discount_id = None, None
    cart.subtotal = money(subtotal)
    cart.discount_amount = discount_amount(discount, cart.subtotal)
    cart.total = cart.subtotal - cart.discount_amount
    db.commit()
    db.refresh(cart)


# ----------------------------------------------------------------------------- paiement simulé
def _luhn_ok(number: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def simulate_card_payment(card: dict | None) -> None:
    """Simulation : AUCUNE donnée de carte n'est stockée ni journalisée.
    Sans carte fournie, le paiement est accepté (démo). 4000 0000 0000 0002 = refusé."""
    if not card:
        return
    number = re.sub(r"[\s-]", "", str(card.get("number", "")))
    if not number.isdigit() or not 13 <= len(number) <= 19 or not _luhn_ok(number):
        raise HTTPException(422, "numéro de carte invalide.")
    if number == DECLINED_TEST_CARD:
        raise HTTPException(402, "paiement refusé par la banque (simulation).")


# ----------------------------------------------------------------------------- validation de commande
def _next_number(db: Session, year: int) -> str:
    prefix = f"FAC-{year}-"
    last = db.scalar(select(func.max(Order.number)).where(Order.number.like(prefix + "%")))
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


def units_last_24h(db: Session, user: User) -> int:
    """Articles commandés par ce compte depuis 24 h : commandes payées ou livrées (date de paiement)
    et trocs en attente (au plus 2, expirés au bout de 48 h)."""
    since = utcnow() - timedelta(hours=24)
    recent = or_(Order.status == "pending", (Order.status.in_(("paid", "delivered"))) & (Order.paid_at >= since))
    return db.scalar(select(func.coalesce(func.sum(OrderItem.quantity), 0))
                     .join(Order, Order.id == OrderItem.order_id)
                     .where(Order.user_id == user.id, recent)) or 0


def checkout(db: Session, user: User, payment_method: str, code: str | None,
             items: list[tuple[int, int]] | None, card: dict | None, barter: dict | None) -> Order:
    """Transforme le panier en commande, dans UNE transaction : tout passe ou rien."""
    from app.services import pricing  # import local : pricing dépend de ce module
    expire_stale_barters(db)  # libère le stock des trocs abandonnés avant de le vérifier
    cart = get_cart(db, user)
    try:
        if items:  # le front peut envoyer son panier local plutôt que d'utiliser /api/cart
            clear_cart(db, cart)
            for product_id, qty in items:
                add_item(db, cart, product_id, qty)
        lines = order_lines(db, cart)
        if not lines:
            raise HTTPException(400, "le panier est vide.")
        units = sum(line.quantity for line, _ in lines)
        if units > MAX_UNITS_PER_ORDER:
            raise HTTPException(422, f"une commande contient au plus {MAX_UNITS_PER_ORDER} articles.")
        already = units_last_24h(db, user)
        if already + units > MAX_UNITS_PER_DAY:
            raise HTTPException(429, f"limite de {MAX_UNITS_PER_DAY} articles par 24 h atteinte "
                                     f"({already} déjà commandés) : le comptoir sert tout le monde.")

        if code:
            cart.discount_id = find_valid_discount(db, code).id
        discount = db.get(Discount, cart.discount_id) if cart.discount_id else None
        if discount is not None:
            discount = find_valid_discount(db, discount.code)  # re-validation au moment de payer

        if payment_method == "barter":
            if not barter:
                raise HTTPException(422, "offre de troc requise (objet, quantité, valeur estimée).")
            if units > MAX_BARTER_UNITS:
                raise HTTPException(422, f"un troc couvre au plus {MAX_BARTER_UNITS} articles : "
                                         f"réglez le reste au jeton ou en plusieurs fois.")
            if pending_barters(db, user) >= MAX_PENDING_BARTERS:
                raise HTTPException(409, f"vous avez déjà {MAX_PENDING_BARTERS} trocs en attente : "
                                         f"attendez la réponse du comptoir.")
        else:
            simulate_card_payment(card)

        # Prix figés : ce sont ceux de la base à l'instant T
        subtotal = Decimal("0.00")
        for line, product in lines:
            line.unit_price = product.price
            subtotal += money(product.price) * line.quantity
            # décrément atomique : échoue si un autre acheteur a pris le stock entre-temps
            res = db.execute(update(Product).where(Product.id == product.id, Product.stock >= line.quantity)
                             .values(stock=Product.stock - line.quantity))
            if res.rowcount != 1:
                raise HTTPException(409, f"stock insuffisant pour « {product.name} ».")
            # Bourse du cuivre : l'achat fait monter le cours de 4 % (après avoir figé le prix payé)
            db.refresh(product)
            pricing.bump(db, product, pricing.PURCHASE_RISE, "purchase")
        if discount is not None:
            res = db.execute(update(Discount).where(
                Discount.id == discount.id,
                or_(Discount.max_uses.is_(None), Discount.used_count < Discount.max_uses),
            ).values(used_count=Discount.used_count + 1))
            if res.rowcount != 1:
                raise HTTPException(400, "ce code promo a atteint son nombre maximal d'utilisations.")

        cart.subtotal = money(subtotal)
        cart.discount_amount = discount_amount(discount, cart.subtotal)
        cart.total = cart.subtotal - cart.discount_amount
        cart.payment_method = payment_method
        if payment_method == "barter":
            cart.status = "pending"  # en attente de l'acceptation du troc
        else:
            cart.status, cart.paid_at = "paid", utcnow()
        db.flush()
        db.refresh(cart)  # récupère le numéro si le trigger MySQL l'a déjà posé
        if not cart.number:
            cart.number = _next_number(db, utcnow().year)
        if payment_method == "barter":
            db.add(BarterTransaction(user_id=user.id, order_id=cart.id, offered_item=barter["offered_item"],
                                     offered_quantity=barter["offered_quantity"],
                                     estimated_value=money(barter["estimated_value"]),
                                     created_at=utcnow()))  # en UTC, comme la comparaison d'expiration
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(cart)
    return cart


# ----------------------------------------------------------------------------- suivi des commandes (dashboard)
# Transitions autorisées depuis le dashboard. pending → paid passe UNIQUEMENT par l'acceptation du troc.
ORDER_TRANSITIONS = {"pending": {"cancelled"}, "paid": {"delivered", "cancelled"}}


def _proposed_barter(db: Session, order: Order) -> BarterTransaction | None:
    return db.scalar(select(BarterTransaction).where(BarterTransaction.order_id == order.id,
                                                     BarterTransaction.status == "proposed"))


def _cancel(db: Session, order: Order) -> None:
    """Annulation : le stock revient en réserve, le code promo est rendu, un troc en attente est refusé.
    Ne valide pas la transaction (l'appelant commit)."""
    for line, _ in order_lines(db, order):
        db.execute(update(Product).where(Product.id == line.product_id).values(stock=Product.stock + line.quantity))
    if order.discount_id:
        db.execute(update(Discount).where(Discount.id == order.discount_id, Discount.used_count > 0)
                   .values(used_count=Discount.used_count - 1))
    barter = _proposed_barter(db, order)
    if barter is not None:
        barter.status, barter.decided_at = "refused", utcnow()
    order.status = "cancelled"


def pending_barters(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).select_from(BarterTransaction)
                     .join(Order, Order.id == BarterTransaction.order_id)
                     .where(BarterTransaction.user_id == user.id, BarterTransaction.status == "proposed",
                            Order.status == "pending"))


def expire_stale_barters(db: Session, force: bool = False) -> int:
    """Refuse d'office les trocs restés sans réponse plus de 48 h : commande annulée, stock et code rendus.
    Calcul « paresseux » (déclenché par le catalogue, le paiement et la liste des trocs), au plus
    une fois par minute. Renvoie le nombre de trocs expirés."""
    global _last_expiry_check
    if not force and time.monotonic() - _last_expiry_check < EXPIRY_CHECK_EVERY:
        return 0
    _last_expiry_check = time.monotonic()
    stale = db.scalars(select(BarterTransaction).where(BarterTransaction.status == "proposed",
                                                       BarterTransaction.created_at < utcnow() - BARTER_TTL)).all()
    expired = 0
    try:
        for barter in stale:
            order = db.get(Order, barter.order_id) if barter.order_id else None
            if order is not None and order.status == "pending":
                _cancel(db, order)  # passe aussi le troc en « refused »
            else:
                barter.status, barter.decided_at = "refused", utcnow()
            expired += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return expired


def set_order_status(db: Session, order: Order, status: str) -> Order:
    if status == order.status:
        return order
    if status not in ORDER_TRANSITIONS.get(order.status, set()):
        if order.status == "pending" and status == "paid":
            raise HTTPException(409, "commande réglée par troc : acceptez ou refusez le troc.")
        raise HTTPException(409, f"passage de « {order.status} » à « {status} » impossible.")
    try:
        if status == "cancelled":
            _cancel(db, order)
        else:  # delivered
            order.status, order.delivered_at = "delivered", utcnow()
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(order)
    return order


def decide_barter(db: Session, barter: BarterTransaction, accept: bool) -> BarterTransaction:
    """Accepter : la commande passe en « payée ». Refuser : elle est annulée (stock et code rendus)."""
    order = db.get(Order, barter.order_id) if barter.order_id else None
    if barter.status != "proposed" or order is None or order.status != "pending":
        raise HTTPException(409, "ce troc a déjà été traité.")
    try:
        if accept:
            barter.status, barter.decided_at = "accepted", utcnow()
            order.status, order.paid_at = "paid", utcnow()
        else:
            _cancel(db, order)  # passe aussi le troc en « refused »
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(barter)
    return barter
