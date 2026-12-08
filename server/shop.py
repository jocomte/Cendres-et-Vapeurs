"""Boutique : vitrine dynamique & votes (#10), tunnel d'achat, remises & factures (#11).

Règles de la « bourse du cuivre » (consigne PDF) :
  - consulter un produit fait monter son cours de 1 à 4 % ;
  - l'acheter le fait monter de 4 % ;
  - l'offre le fait redescendre doucement vers son cours de base.
Le navigateur n'envoie jamais de prix : tout est recalculé ici à partir de la base.
"""
import random
import time
from decimal import ROUND_HALF_UP, Decimal
from html import escape

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

import journal
from database import db
from security import level_of, optional_user, require, user_from_token

router = APIRouter(prefix="/api")
CENT = Decimal("0.01")


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


# =====================================================================
#  #10 — Vitrine dynamique & système de vote
# =====================================================================
PRODUCT_SELECT = """
    SELECT p.id, p.name, p.category, p.description, p.base_price, p.price, p.previous_price, p.stock,
           (SELECT COUNT(*) FROM product_likes AS l WHERE l.product_id = p.id) AS likes,
           EXISTS (SELECT 1 FROM product_likes AS l WHERE l.product_id = p.id AND l.user_id = %s) AS liked
    FROM products AS p
    WHERE p.is_active = TRUE
"""

_last_drift = 0.0


def _market_drift(connection, cursor) -> None:
    """L'offre fait redescendre les cours : toutes les 4 s au plus, 2 produits
    au hasard se rapprochent de leur cours de base (calcul « paresseux » à la lecture)."""
    global _last_drift
    if time.time() - _last_drift < 4:
        return
    _last_drift = time.time()
    cursor.execute("SELECT id, base_price, price FROM products WHERE is_active = TRUE ORDER BY RAND() LIMIT 2")
    for row in cursor.fetchall():
        base, price = Decimal(row["base_price"]), Decimal(row["price"])
        noise = Decimal(str(random.uniform(-0.55, 0.45))) * Decimal("0.03") * base
        new = max(base * Decimal("0.6"), price + (base - price) * Decimal("0.06") + noise)
        cursor.execute("UPDATE products SET previous_price = price, price = %s WHERE id = %s", (money(new), row["id"]))
    connection.commit()


def _bump(cursor, product_id: int, pct: Decimal, reason: str) -> None:
    """Fait monter le cours d'un produit et l'inscrit dans price_history."""
    cursor.execute("SELECT price FROM products WHERE id = %s", (product_id,))
    old = Decimal(cursor.fetchone()["price"])
    new = money(old * (1 + pct))
    cursor.execute("UPDATE products SET previous_price = price, price = %s WHERE id = %s", (new, product_id))
    cursor.execute(
        "INSERT INTO price_history (product_id, old_price, new_price, reason) VALUES (%s, %s, %s, %s)",
        (product_id, old, new, reason),
    )


def _product(cursor, product_id: int, user_id) -> dict:
    cursor.execute(PRODUCT_SELECT + " AND p.id = %s", (user_id, product_id))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="produit introuvable.")
    row["liked"] = bool(row["liked"])
    return row


@router.get("/products")
def list_products(user: dict | None = Depends(optional_user)):
    """Catalogue (invités compris), trié par popularité."""
    with db() as (connection, cursor):
        _market_drift(connection, cursor)
        cursor.execute(PRODUCT_SELECT + " ORDER BY likes DESC, p.name", (user["id"] if user else None,))
        rows = cursor.fetchall()
    for row in rows:
        row["liked"] = bool(row["liked"])
    return rows


@router.get("/products/{product_id}")
def view_product(product_id: int, user: dict | None = Depends(optional_user)):
    """Détail d'un produit : la consultation fait monter le cours (+1 à 4 %)."""
    with db() as (connection, cursor):
        _product(cursor, product_id, None)  # 404 si absent
        _bump(cursor, product_id, Decimal(str(random.uniform(0.01, 0.04))), "view")
        connection.commit()
        return _product(cursor, product_id, user["id"] if user else None)


def _set_like(product_id: int, user: dict, liked: bool) -> dict:
    with db() as (connection, cursor):
        _product(cursor, product_id, None)
        if liked:
            # Le trigger product_likes_min_role revérifie le rôle en base
            cursor.execute("INSERT IGNORE INTO product_likes (user_id, product_id) VALUES (%s, %s)", (user["id"], product_id))
        else:
            cursor.execute("DELETE FROM product_likes WHERE user_id = %s AND product_id = %s", (user["id"], product_id))
        connection.commit()
        row = _product(cursor, product_id, user["id"])
    if liked:
        journal.log(user["name"], f"a voté pour « {row['name']} ».", "info", user["id"])
    return {"likes": row["likes"], "liked": row["liked"]}


@router.post("/products/{product_id}/like")
def like(product_id: int, user: dict = Depends(require(1))):
    return _set_like(product_id, user, True)


@router.delete("/products/{product_id}/like")
def unlike(product_id: int, user: dict = Depends(require(1))):
    return _set_like(product_id, user, False)


class ProductPatch(BaseModel):
    stock: int | None = Field(default=None, ge=0)
    price: float | None = Field(default=None, gt=0)


@router.patch("/products/{product_id}")
def update_product(product_id: int, body: ProductPatch, editor: dict = Depends(require(2))):
    """Éditeurs/admins : réapprovisionner (stock) ou fixer le cours (price)."""
    with db() as (connection, cursor):
        current = _product(cursor, product_id, None)
        if body.stock is not None:
            cursor.execute("UPDATE products SET stock = %s WHERE id = %s", (body.stock, product_id))
            journal.log(editor["name"], f"a réapprovisionné « {current['name']} » (stock {body.stock}).", "ok", editor["id"])
        if body.price is not None:
            new = money(body.price)
            cursor.execute("UPDATE products SET previous_price = price, price = %s WHERE id = %s", (new, product_id))
            cursor.execute(
                "INSERT INTO price_history (product_id, old_price, new_price, reason) VALUES (%s, %s, %s, 'manual')",
                (product_id, current["price"], new),
            )
        connection.commit()
    return {"ok": True}


# =====================================================================
#  #11 — Remises, commandes, paiement simulé, factures
# =====================================================================
VALID_DISCOUNT = """
    SELECT id, code, discount_type, value FROM discounts
    WHERE code = %s AND is_active = TRUE
      AND (valid_from  IS NULL OR valid_from  <= NOW())
      AND (valid_until IS NULL OR valid_until >  NOW())
      AND (max_uses    IS NULL OR used_count  <  max_uses)
"""


class PromoIn(BaseModel):
    code: str = Field(min_length=1, max_length=50)


@router.post("/promos/validate")
def validate_promo(body: PromoIn, _: dict = Depends(require(1))):
    with db() as (_connection, cursor):
        cursor.execute(VALID_DISCOUNT, (body.code.strip().upper(),))
        row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="code de remise inconnu ou expiré.")
    return {"code": row["code"], "discount_type": row["discount_type"], "value": row["value"]}


class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=999)


class OrderIn(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)
    discount_code: str | None = None
    payment_method: str = Field(default="card_simulated", pattern="^(card_simulated|barter)$")


ORDER_SELECT = """
    SELECT o.id, o.number, o.created_at, o.subtotal, o.discount_amount, o.total, o.status,
           u.display_name AS client, u.email AS client_email, d.code AS discount_code,
           (SELECT COALESCE(SUM(i.quantity), 0) FROM order_items AS i WHERE i.order_id = o.id) AS items
    FROM orders AS o
    JOIN users AS u ON u.id = o.user_id
    LEFT JOIN discounts AS d ON d.id = o.discount_id
"""


def _order_lines(cursor, order_id: int) -> list[dict]:
    cursor.execute(
        """SELECT i.product_id, p.name, i.quantity, i.unit_price
           FROM order_items AS i JOIN products AS p ON p.id = i.product_id
           WHERE i.order_id = %s ORDER BY i.id""",
        (order_id,),
    )
    return cursor.fetchall()


@router.post("/orders", status_code=201)
def create_order(body: OrderIn, user: dict = Depends(require(1))):
    """Valide la commande : prix relus en base, remise vérifiée, stock contrôlé,
    tout dans UNE transaction (soit tout passe, soit rien n'est enregistré)."""
    quantities: dict[int, int] = {}
    for item in body.items:  # un même produit envoyé deux fois → quantités additionnées
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity

    with db() as (connection, cursor):
        connection.start_transaction()
        ids = list(quantities)
        marks = ", ".join(["%s"] * len(ids))
        # FOR UPDATE : verrouille les lignes pour éviter de vendre deux fois le dernier article
        cursor.execute(f"SELECT id, name, price, stock FROM products WHERE is_active = TRUE AND id IN ({marks}) FOR UPDATE", ids)
        products = {row["id"]: row for row in cursor.fetchall()}
        for pid, qty in quantities.items():
            if pid not in products:
                raise HTTPException(status_code=404, detail=f"produit {pid} introuvable.")
            if products[pid]["stock"] < qty:
                raise HTTPException(status_code=409, detail=f"stock insuffisant pour « {products[pid]['name']} ».")

        subtotal = money(sum(Decimal(products[pid]["price"]) * qty for pid, qty in quantities.items()))

        discount_id, discount_amount = None, Decimal("0.00")
        if body.discount_code:
            cursor.execute(VALID_DISCOUNT + " FOR UPDATE", (body.discount_code.strip().upper(),))
            discount = cursor.fetchone()
            if not discount:
                raise HTTPException(status_code=404, detail="code de remise inconnu ou expiré.")
            value = Decimal(discount["value"])
            discount_amount = money(subtotal * value / 100) if discount["discount_type"] == "percent" else min(money(value), subtotal)
            discount_id = discount["id"]
            cursor.execute("UPDATE discounts SET used_count = used_count + 1 WHERE id = %s", (discount_id,))

        # status 'paid' → le trigger orders_before_insert génère le numéro FAC-AAAA-NNNN
        cursor.execute(
            """INSERT INTO orders (user_id, discount_id, subtotal, discount_amount, total, status, payment_method, paid_at)
               VALUES (%s, %s, %s, %s, %s, 'paid', %s, NOW())""",
            (user["id"], discount_id, subtotal, discount_amount, subtotal - discount_amount, body.payment_method),
        )
        order_id = cursor.lastrowid
        for pid, qty in quantities.items():
            cursor.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s, %s, %s, %s)",
                (order_id, pid, qty, products[pid]["price"]),
            )
            cursor.execute("UPDATE products SET stock = stock - %s WHERE id = %s", (qty, pid))
            _bump(cursor, pid, Decimal("0.04"), "purchase")  # l'achat fait monter le cours
        connection.commit()

        cursor.execute(ORDER_SELECT + " WHERE o.id = %s", (order_id,))
        order = cursor.fetchone()
        order["lines"] = _order_lines(cursor, order_id)
    journal.log(user["name"], f"a réglé la commande {order['number']} ({order['total']} Cu).", "ok", user["id"])
    return order


@router.get("/orders")
def list_orders(_: dict = Depends(require(2))):
    """Toutes les commandes validées (éditeurs/admins)."""
    with db() as (_connection, cursor):
        cursor.execute(ORDER_SELECT + " WHERE o.status <> 'cart' ORDER BY o.created_at")
        return cursor.fetchall()


@router.get("/orders/{number}/invoice", response_class=HTMLResponse)
def invoice(number: str, token: str = Query(default="")):
    """Facture HTML imprimable (Ctrl+P → PDF). Le jeton passe dans l'URL car un
    simple lien ne peut pas envoyer d'en-tête Authorization.
    Accès : le client de la commande, ou un éditeur/admin."""
    user = user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="session expirée, reconnectez-vous.")
    with db() as (_connection, cursor):
        cursor.execute(ORDER_SELECT + " WHERE o.number = %s", (number,))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="facture introuvable.")
        if order["client_email"] != user["email"] and level_of(user) < 2:
            raise HTTPException(status_code=403, detail="cette facture ne vous appartient pas.")
        lines = _order_lines(cursor, order["id"])

    def fr(value) -> str:
        return f"{Decimal(value):.2f}".replace(".", ",")

    rows = "".join(
        f"<tr><td>{escape(line['name'])}</td><td>{line['quantity']}</td><td>{fr(line['unit_price'])}</td>"
        f"<td class='r'>{fr(Decimal(line['unit_price']) * line['quantity'])} Cu</td></tr>"
        for line in lines
    )
    remise = escape(order["discount_code"]) if order["discount_code"] else "(aucune)"
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Facture {escape(number)}</title>
<style>
 body{{margin:0;background:#120F0C;font-family:'Courier New',monospace;color:#2A1F15}}
 .page{{max-width:760px;margin:30px auto;background:#F3EAD7;padding:44px;border-radius:4px}}
 .head{{display:flex;justify-content:space-between;border-bottom:3px double #6e4220;padding-bottom:16px}}
 h1{{margin:0;font-size:26px;letter-spacing:3px}} table{{width:100%;border-collapse:collapse;margin-top:18px}}
 th{{text-align:left;font-size:11px;letter-spacing:2px;color:#5a4632;border-bottom:2px solid #6e4220;padding:8px}}
 td{{padding:8px;border-bottom:1px solid #cdbb9a}} .r{{text-align:right}}
 .sum{{margin:16px 0 0 auto;max-width:300px;display:grid;grid-template-columns:1fr auto;gap:6px}}
 .net{{border-top:2px solid #2A1F15;padding-top:6px;font-weight:bold}} .foot{{margin-top:28px;font-size:12px;color:#5a4632}}
 button{{display:block;margin:20px auto 0;padding:10px 18px;font:bold 14px 'Courier New';background:#D4A75A;border:2px solid #8a6230;cursor:pointer}}
 @media print{{body{{background:#fff}} .page{{margin:0}} button{{display:none}}}}
</style></head><body><div class="page">
 <div class="head"><div><h1>CENDRES &amp; VAPEUR</h1><div>Comptoir de la zone franche · secteur 7</div></div>
 <div class="r"><strong>FACTURE {escape(number)}</strong><div>Émise le {order['created_at']:%d/%m/%Y}</div>
 <div>Client : {escape(order['client'])}</div></div></div>
 <table><thead><tr><th>Article</th><th>Qté</th><th>Cours</th><th class="r">Total</th></tr></thead><tbody>{rows}</tbody></table>
 <div class="sum"><span>Sous-total</span><span>{fr(order['subtotal'])} Cu</span>
 <span>Remise {remise}</span><span>−{fr(order['discount_amount'])} Cu</span>
 <span class="net">Net à payer</span><span class="net">{fr(order['total'])} Cu</span></div>
 <p class="foot">Réglé par jeton simulé — la Guilde ne rembourse pas les cendres.</p>
 <button onclick="print()">Imprimer / enregistrer en PDF</button></div></body></html>"""
