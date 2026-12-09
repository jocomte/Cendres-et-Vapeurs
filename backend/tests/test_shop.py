"""Panier, remises, validation de commande, facture : critères d'acceptation de l'issue #11."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import app.models as m
from app.main import app
from app.core.security import create_access_token
from app.services.shop import utcnow

client = TestClient(app)


def hdr(uid):
    return {"Authorization": f"Bearer {create_access_token(uid)}"}


@pytest.fixture
def uid(make_user):
    return make_user()


@pytest.fixture
def product(db):
    def _p(name="Masque", price=50, stock=10, active=True):
        p = m.Product(name=name, category="Survie", base_price=price, price=price, previous_price=price,
                      stock=stock, is_active=active)
        db.add(p); db.commit()
        return p.id
    return _p


@pytest.fixture
def promo(db):
    def _d(code="ASH10", type="percent", value=10, **kw):
        d = m.Discount(code=code, discount_type=type, value=value, **kw)
        db.add(d); db.commit()
        return d.id
    return _d


def add(uid, pid, qty=1):
    return client.post("/api/cart/items", json={"product_id": pid, "quantity": qty}, headers=hdr(uid))


# ------------------------------------------------------------------ panier
def test_cart_requires_login():
    assert client.get("/api/cart").status_code == 401


def test_add_merge_update_remove(uid, product):
    a, b = product("A", 10), product("B", 2.5)
    add(uid, a, 2); r = add(uid, a, 1)
    assert r.json()["items"][0]["quantity"] == 3
    add(uid, b, 4)
    cart = client.get("/api/cart", headers=hdr(uid)).json()
    assert cart["subtotal"] == 40.0 and cart["item_count"] == 7
    r = client.patch(f"/api/cart/items/{a}", json={"quantity": 1}, headers=hdr(uid))
    assert r.json()["subtotal"] == 20.0
    r = client.delete(f"/api/cart/items/{b}", headers=hdr(uid))
    assert r.json()["subtotal"] == 10.0 and len(r.json()["items"]) == 1
    r = client.patch(f"/api/cart/items/{a}", json={"quantity": 0}, headers=hdr(uid))
    assert r.json()["items"] == []
    assert client.delete(f"/api/cart/items/{a}", headers=hdr(uid)).status_code == 404


def test_stock_and_unknown_product(uid, product):
    p = product(stock=2)
    assert add(uid, p, 3).status_code == 409
    assert add(uid, 9999).status_code == 404
    assert add(uid, product("Off", active=False)).status_code == 404
    assert add(uid, p, 0).status_code == 422


def test_carts_are_per_user(uid, make_user, product):
    other = make_user(role="editor", email="e@zone-franche.org")
    add(uid, product())
    assert client.get("/api/cart", headers=hdr(other)).json()["items"] == []


# ------------------------------------------------------------------ remises
def test_percent_and_fixed_discount(uid, product, promo):
    add(uid, product(price=100), 1)
    promo("PCT", "percent", 15); promo("FIX", "fixed", 30)
    r = client.post("/api/cart/discount", json={"code": "pct"}, headers=hdr(uid)).json()  # insensible à la casse
    assert r["discount_amount"] == 15.0 and r["total"] == 85.0
    r = client.post("/api/cart/discount", json={"code": "FIX"}, headers=hdr(uid)).json()
    assert r["discount_amount"] == 30.0 and r["total"] == 70.0
    r = client.delete("/api/cart/discount", headers=hdr(uid)).json()
    assert r["total"] == 100.0 and r["discount"] is None


def test_fixed_discount_never_exceeds_subtotal(uid, product, promo):
    add(uid, product(price=20))
    promo("BIG", "fixed", 500)
    r = client.post("/api/cart/discount", json={"code": "BIG"}, headers=hdr(uid)).json()
    assert r["discount_amount"] == 20.0 and r["total"] == 0.0


@pytest.mark.parametrize("kw,status", [
    ({"is_active": False}, 400),
    ({"valid_until": utcnow() - timedelta(days=1)}, 400),
    ({"valid_from": utcnow() + timedelta(days=1)}, 400),
    ({"max_uses": 1, "used_count": 1}, 400),
])
def test_invalid_codes_rejected(uid, product, promo, kw, status):
    add(uid, product()); promo("BAD", **kw)
    assert client.post("/api/cart/discount", json={"code": "BAD"}, headers=hdr(uid)).status_code == status
    assert client.post("/api/promos/validate", json={"code": "BAD"}, headers=hdr(uid)).status_code == status


def test_unknown_code_404(uid):
    assert client.post("/api/promos/validate", json={"code": "NOPE"}, headers=hdr(uid)).status_code == 404


def test_promos_validate_preview(uid, product, promo, db):
    add(uid, product(price=80)); promo("ASH10", "percent", 10)
    r = client.post("/api/promos/validate", json={"code": "ASH10"}, headers=hdr(uid)).json()
    assert r["valid"] and r["discount_amount"] == 8.0 and r["total"] == 72.0
    r = client.post("/api/promos/validate", json={"code": "ASH10", "subtotal": 200}, headers=hdr(uid)).json()
    assert r["discount_amount"] == 20.0
    assert db.query(m.Discount).one().used_count == 0  # la validation ne consomme rien


# ------------------------------------------------------------------ commande (critère d'acceptation)
def test_checkout_creates_order_with_discount_and_invoice(uid, product, promo, db):
    p1, p2 = product("A", 50, stock=5), product("B", 25.5, stock=3)
    promo("ASH10", "percent", 10, max_uses=5)
    add(uid, p1, 2); add(uid, p2, 1)
    r = client.post("/api/orders", json={"code": "ASH10"}, headers=hdr(uid))
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["status"] == "paid" and o["number"].startswith("FAC-")
    assert o["subtotal"] == 125.5 and o["discount_amount"] == 12.55 and o["total"] == 112.95
    # enregistrement SQL
    row = db.get(m.Order, o["id"])
    assert row.status == "paid" and float(row.total) == 112.95 and row.discount_id is not None and row.paid_at
    assert db.query(m.OrderItem).filter_by(order_id=row.id).count() == 2
    # effets de bord : stock décrémenté, remise consommée, nouveau panier vide
    db.expire_all()
    assert db.get(m.Product, p1).stock == 3 and db.get(m.Product, p2).stock == 2
    assert db.query(m.Discount).one().used_count == 1
    assert client.get("/api/cart", headers=hdr(uid)).json()["items"] == []
    # facture exploitable
    html = client.get(f"/api/orders/{o['id']}/invoice", headers=hdr(uid))
    assert html.status_code == 200 and o["number"] in html.text and "112,95" in html.text and "ASH10" in html.text
    pdf = client.get(f"/api/orders/{o['id']}/invoice.pdf", headers=hdr(uid))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["content-type"] == "application/pdf"


def test_checkout_with_items_in_body(uid, product):
    p = product(price=10)
    r = client.post("/api/orders", json={"items": [{"product_id": p, "quantity": 2}, {"product_id": p, "quantity": 1}]},
                    headers=hdr(uid))
    assert r.status_code == 201 and r.json()["total"] == 30.0


def test_client_cannot_dictate_prices(uid, product):
    p = product(price=10)
    r = client.post("/api/orders", json={"items": [{"product_id": p, "quantity": 1, "unit_price": 0.01}], "total": 0.01},
                    headers=hdr(uid))
    assert r.json()["total"] == 10.0


def test_empty_cart_refused(uid):
    assert client.post("/api/orders", json={}, headers=hdr(uid)).status_code == 400


def test_checkout_is_atomic_on_stock_failure(uid, product, promo, db):
    p1, p2 = product("A", stock=5), product("B", stock=1)
    promo("ASH10", "percent", 10)
    add(uid, p1, 2); add(uid, p2, 1)
    db.query(m.Product).filter_by(id=p2).update({"stock": 0}); db.commit()  # un autre acheteur est passé avant
    r = client.post("/api/orders", json={"code": "ASH10"}, headers=hdr(uid))
    assert r.status_code == 409
    db.expire_all()
    assert db.get(m.Product, p1).stock == 5                      # rien n'a été décrémenté
    assert db.query(m.Discount).one().used_count == 0            # remise non consommée
    assert db.query(m.Order).filter(m.Order.status != "cart").count() == 0


def test_promo_usage_limit_enforced_at_checkout(uid, make_user, product, promo):
    p = product(stock=10); promo("ONCE", "fixed", 5, max_uses=1)
    other = make_user(role="editor", email="e@zone-franche.org")
    assert client.post("/api/orders", json={"code": "ONCE", "items": [{"product_id": p, "quantity": 1}]},
                       headers=hdr(uid)).status_code == 201
    r = client.post("/api/orders", json={"code": "ONCE", "items": [{"product_id": p, "quantity": 1}]}, headers=hdr(other))
    assert r.status_code == 400


def test_simulated_payment(uid, product):
    p = product(price=10)
    body = lambda n: {"items": [{"product_id": p, "quantity": 1}], "card": {"number": n, "exp": "12/30", "cvc": "123"}}  # noqa: E731
    assert client.post("/api/orders", json=body("1234"), headers=hdr(uid)).status_code == 422
    assert client.post("/api/orders", json=body("4000 0000 0000 0002"), headers=hdr(uid)).status_code == 402
    assert client.post("/api/orders", json=body("4242 4242 4242 4242"), headers=hdr(uid)).status_code == 201


def test_barter_order_is_pending_with_transaction(uid, product, db):
    p = product(price=40)
    r = client.post("/api/orders", headers=hdr(uid), json={
        "payment_method": "barter", "items": [{"product_id": p, "quantity": 1}],
        "barter": {"offered_item": "Boussole", "offered_quantity": 1, "estimated_value": 40}})
    assert r.status_code == 201 and r.json()["status"] == "pending"
    assert db.query(m.BarterTransaction).one().status == "proposed"
    assert client.post("/api/orders", headers=hdr(uid), json={
        "payment_method": "barter", "items": [{"product_id": p, "quantity": 1}]}).status_code == 422


# ------------------------------------------------------------------ accès aux commandes / factures
def test_orders_are_private_but_staff_sees_all(uid, make_user, product):
    """Règle du serveur de mamad (dashboard) : éditeurs et admins voient toutes les commandes."""
    other = make_user(role="user", email="u2@zone-franche.org")
    editor = make_user(role="editor", email="e@zone-franche.org")
    oid = client.post("/api/orders", json={"items": [{"product_id": product(), "quantity": 1}]}, headers=hdr(uid)).json()["id"]
    assert client.get(f"/api/orders/{oid}", headers=hdr(other)).status_code == 404
    assert client.get(f"/api/orders/{oid}/invoice.pdf", headers=hdr(other)).status_code == 404
    assert client.get(f"/api/orders/{oid}", headers=hdr(editor)).status_code == 200
    assert len(client.get("/api/orders", headers=hdr(uid)).json()) == 1
    assert client.get("/api/orders", headers=hdr(other)).json() == []
    assert client.get("/api/orders?scope=all", headers=hdr(uid)).status_code == 403
    assert len(client.get("/api/orders", headers=hdr(editor)).json()) == 1          # dashboard : tout par défaut
    assert client.get("/api/orders?scope=mine", headers=hdr(editor)).json() == []


def test_invoice_escapes_html(uid, product):
    p = product(name="<script>alert(1)</script>")
    oid = client.post("/api/orders", json={"items": [{"product_id": p, "quantity": 1}]}, headers=hdr(uid)).json()["id"]
    html = client.get(f"/api/orders/{oid}/invoice", headers=hdr(uid)).text
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html
    assert client.get(f"/api/orders/{oid}/invoice.pdf", headers=hdr(uid)).status_code == 200
