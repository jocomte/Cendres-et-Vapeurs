"""Dashboard (#18) : codes de remise, suivi des commandes, décisions de troc, droits d'accès."""
import pytest
from fastapi.testclient import TestClient

import app.models as m
from app.core.security import create_access_token
from app.main import app

client = TestClient(app)


def hdr(uid):
    return {"Authorization": f"Bearer {create_access_token(uid)}"}


@pytest.fixture
def staff(make_user):
    return make_user("editor")


@pytest.fixture
def citizen(make_user):
    return make_user("user")


@pytest.fixture
def product(db):
    def _p(name="Masque", price=50, stock=10):
        p = m.Product(name=name, category="Survie", base_price=price, price=price, previous_price=price, stock=stock)
        db.add(p); db.commit()
        return p.id
    return _p


def stock(db, pid):
    db.expire_all()
    return db.get(m.Product, pid).stock


def buy(uid, pid, qty=2, **extra):
    body = {"items": [{"product_id": pid, "quantity": qty}], **extra}
    r = client.post("/api/orders", json=body, headers=hdr(uid))
    assert r.status_code == 201, r.text
    return r.json()


BARTER = {"payment_method": "barter",
          "barter": {"offered_item": "Bobine de cuivre", "offered_quantity": 3, "estimated_value": 90}}


# ------------------------------------------------------------------ droits
@pytest.mark.parametrize("method,url", [
    ("get", "/api/promos"), ("post", "/api/promos"), ("patch", "/api/promos/1"), ("delete", "/api/promos/1"),
    ("get", "/api/barters"), ("post", "/api/barters/1/accept"), ("post", "/api/barters/1/refuse"),
    ("patch", "/api/orders/1/status"),
])
def test_dashboard_routes_refuse_simple_users(citizen, method, url):
    assert getattr(client, method)(url, headers=hdr(citizen)).status_code == 403
    assert getattr(client, method)(url).status_code == 401


# ------------------------------------------------------------------ codes de remise
def test_promo_crud_and_state(staff, citizen):
    r = client.post("/api/promos", json={"code": "cendre20", "discount_type": "percent", "value": 20, "max_uses": 2},
                    headers=hdr(staff))
    assert r.status_code == 201
    promo = r.json()
    assert promo["code"] == "CENDRE20" and promo["state"] == "active" and promo["used_count"] == 0

    # doublon insensible à la casse
    dup = client.post("/api/promos", json={"code": "Cendre20", "discount_type": "fixed", "value": 5}, headers=hdr(staff))
    assert dup.status_code == 409

    # le code fonctionne au panier
    ok = client.post("/api/promos/validate", json={"code": "cendre20", "subtotal": 100}, headers=hdr(citizen))
    assert ok.json()["discount_amount"] == 20.0

    # désactivation → refusé au panier, état « inactive »
    r = client.patch(f"/api/promos/{promo['id']}", json={"is_active": False}, headers=hdr(staff))
    assert r.json()["state"] == "inactive"
    assert client.post("/api/promos/validate", json={"code": "CENDRE20", "subtotal": 100},
                       headers=hdr(citizen)).status_code == 400

    listed = client.get("/api/promos", headers=hdr(staff)).json()
    assert [p["code"] for p in listed] == ["CENDRE20"]

    assert client.delete(f"/api/promos/{promo['id']}", headers=hdr(staff)).status_code == 204
    assert client.get("/api/promos", headers=hdr(staff)).json() == []


@pytest.mark.parametrize("body", [
    {"code": "TROP", "discount_type": "percent", "value": 150},
    {"code": "DATES", "discount_type": "fixed", "value": 5,
     "valid_from": "2026-12-10T00:00:00", "valid_until": "2026-12-01T00:00:00"},
    {"code": "a b", "discount_type": "fixed", "value": 5},
])
def test_promo_rules(staff, body):
    assert client.post("/api/promos", json=body, headers=hdr(staff)).status_code == 422


def test_used_promo_cannot_be_deleted(staff, citizen, product):
    pid = product()
    promo = client.post("/api/promos", json={"code": "ASH5", "discount_type": "fixed", "value": 5},
                        headers=hdr(staff)).json()
    order = buy(citizen, pid, discount_code="ASH5")
    assert order["discount_amount"] == 5.0
    assert client.delete(f"/api/promos/{promo['id']}", headers=hdr(staff)).status_code == 409
    # plafond inférieur au nombre d'utilisations déjà faites
    assert client.patch(f"/api/promos/{promo['id']}", json={"max_uses": 1},
                        headers=hdr(staff)).status_code == 200
    r = client.get("/api/promos", headers=hdr(staff)).json()[0]
    assert r["used_count"] == 1 and r["state"] == "exhausted"


# ------------------------------------------------------------------ suivi des commandes
def test_deliver_then_no_more_changes(staff, citizen, product):
    order = buy(citizen, product())
    r = client.patch(f"/api/orders/{order['number']}/status", json={"status": "delivered"}, headers=hdr(staff))
    assert r.status_code == 200 and r.json()["status"] == "delivered" and r.json()["delivered_at"]
    again = client.patch(f"/api/orders/{order['number']}/status", json={"status": "cancelled"}, headers=hdr(staff))
    assert again.status_code == 409


def test_cancel_restocks_and_gives_promo_back(db, staff, citizen, product):
    pid = product(stock=10)
    client.post("/api/promos", json={"code": "UNE", "discount_type": "fixed", "value": 1, "max_uses": 1},
                headers=hdr(staff))
    order = buy(citizen, pid, qty=4, discount_code="UNE")
    assert stock(db, pid) == 6
    r = client.patch(f"/api/orders/{order['id']}/status", json={"status": "cancelled"}, headers=hdr(staff))
    assert r.json()["status"] == "cancelled"
    assert stock(db, pid) == 10
    assert client.get("/api/promos", headers=hdr(staff)).json()[0]["used_count"] == 0
    # plus de facture pour une commande annulée
    assert client.get(f"/api/orders/{order['number']}/invoice", headers=hdr(citizen)).status_code == 409


def test_card_order_cannot_jump_back_to_pending_and_unknown_order_404(staff, citizen, product):
    order = buy(citizen, product())
    bad = client.patch(f"/api/orders/{order['number']}/status", json={"status": "pending"}, headers=hdr(staff))
    assert bad.status_code == 422
    assert client.patch("/api/orders/FAC-1999-0001/status", json={"status": "delivered"},
                        headers=hdr(staff)).status_code == 404


# ------------------------------------------------------------------ troc
def test_barter_accept_marks_order_paid(staff, citizen, product):
    order = buy(citizen, product(), **BARTER)
    assert order["status"] == "pending" and order["barter"]["status"] == "proposed"

    # une commande en troc ne se « paie » pas à la main : il faut trancher le troc
    direct = client.patch(f"/api/orders/{order['number']}/status", json={"status": "paid"}, headers=hdr(staff))
    assert direct.status_code == 409

    pending = client.get("/api/barters?status=proposed", headers=hdr(staff)).json()
    assert len(pending) == 1 and pending[0]["order_number"] == order["number"]
    assert pending[0]["client"] == "User" and pending[0]["offered_item"] == "Bobine de cuivre"

    r = client.post(f"/api/barters/{pending[0]['id']}/accept", headers=hdr(staff))
    assert r.status_code == 200 and r.json()["status"] == "accepted" and r.json()["order_status"] == "paid"
    assert client.post(f"/api/barters/{pending[0]['id']}/refuse", headers=hdr(staff)).status_code == 409

    mine = client.get("/api/orders", headers=hdr(citizen)).json()
    assert mine[0]["status"] == "paid" and mine[0]["barter"]["status"] == "accepted"


def test_barter_refuse_cancels_and_restocks(db, staff, citizen, product):
    pid = product(stock=5)
    buy(citizen, pid, qty=5, **BARTER)
    assert stock(db, pid) == 0
    barter = client.get("/api/barters", headers=hdr(staff)).json()[0]
    r = client.post(f"/api/barters/{barter['id']}/refuse", headers=hdr(staff))
    assert r.json()["status"] == "refused" and r.json()["order_status"] == "cancelled"
    assert stock(db, pid) == 5


def test_cancelling_barter_order_refuses_the_barter(staff, citizen, product):
    order = buy(citizen, product(), **BARTER)
    client.patch(f"/api/orders/{order['number']}/status", json={"status": "cancelled"}, headers=hdr(staff))
    assert client.get("/api/barters", headers=hdr(staff)).json()[0]["status"] == "refused"


def test_my_orders_only_mine_even_for_staff(staff, citizen, product):
    pid = product()
    buy(citizen, pid, qty=1)
    buy(staff, pid, qty=1)
    assert len(client.get("/api/orders", headers=hdr(staff)).json()) == 2
    mine = client.get("/api/orders?scope=mine", headers=hdr(staff)).json()
    assert len(mine) == 1 and mine[0]["client"] == "Editor"
    assert len(client.get("/api/orders", headers=hdr(citizen)).json()) == 1


# ------------------------------------------------------------------ suppression d'un citoyen
@pytest.fixture
def admin(make_user):
    return make_user("admin")


def test_only_admin_deletes_users_and_never_himself(admin, staff, citizen):
    assert client.delete(f"/api/users/{citizen}", headers=hdr(staff)).status_code == 403
    assert client.delete(f"/api/users/{citizen}").status_code == 401
    assert client.delete(f"/api/users/{admin}", headers=hdr(admin)).status_code == 403
    assert client.delete("/api/users/9999", headers=hdr(admin)).status_code == 404


def test_delete_user_without_orders(db, admin, citizen, product):
    pid = product()
    client.post(f"/api/products/{pid}/like", headers=hdr(citizen))
    client.post("/api/cart/items", json={"product_id": pid, "quantity": 1}, headers=hdr(citizen))  # panier en cours
    r = client.delete(f"/api/users/{citizen}", headers=hdr(admin))
    assert r.status_code == 200 and r.json()["mode"] == "deleted"
    db.expire_all()
    assert db.get(m.User, citizen) is None
    assert client.get("/api/products").json()[0]["likes"] == 0
    # son jeton ne sert plus à rien
    assert client.get("/api/auth/me", headers=hdr(citizen)).status_code == 401
    assert all(u["id"] != citizen for u in client.get("/api/users", headers=hdr(admin)).json())


def test_delete_user_with_orders_anonymizes_and_keeps_invoices(db, admin, citizen, product):
    pid = product(stock=10)
    paid = buy(citizen, pid, qty=2)
    buy(citizen, pid, qty=3, **BARTER)  # troc en attente → annulé, stock rendu
    assert stock(db, pid) == 5
    r = client.delete(f"/api/users/{citizen}", headers=hdr(admin))
    assert r.json()["mode"] == "anonymized"
    db.expire_all()
    user = db.get(m.User, citizen)
    assert not user.is_active and user.email == f"efface-{citizen}@invalid.local" and "effacé" in user.display_name
    assert stock(db, pid) == 8
    assert client.get("/api/auth/me", headers=hdr(citizen)).status_code == 401
    # la facture reste lisible par l'administration
    inv = client.get(f"/api/orders/{paid['number']}", headers=hdr(admin)).json()
    assert inv["status"] == "paid" and "effacé" in inv["client"]
    # l'adresse est libérée : on peut se réinscrire avec
    assert db.scalar(m.User.__table__.select().where(m.User.email == "user@zone-franche.org")) is None
