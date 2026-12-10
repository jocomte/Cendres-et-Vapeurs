"""Protections des groupes 3 et 4 de l'audit (#19) : plafond du cours, trocs limités et expirés,
jetons hors des URL, en-têtes de sécurité, documentation interactive fermée."""
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.models as m
from app.core import ratelimit as rl
from app.core.security import create_access_token
from app.main import app
from app.routers import telegraph
from app.services import pricing, shop

client = TestClient(app)
BARTER = {"payment_method": "barter",
          "barter": {"offered_item": "Bobine de cuivre", "offered_quantity": 3, "estimated_value": 90}}


def hdr(uid):
    return {"Authorization": f"Bearer {create_access_token(uid)}"}


@pytest.fixture
def product(db):
    def _p(price=100, base=100, stock=100):
        p = m.Product(name=f"Masque {price}-{stock}", category="Survie", base_price=base, price=price,
                      previous_price=price, stock=stock)
        db.add(p)
        db.commit()
        return p.id
    return _p


def order(uid, pid, qty=1, **extra):
    return client.post("/api/orders", json={"items": [{"product_id": pid, "quantity": qty}], **extra},
                       headers=hdr(uid))


def reload(db, model, key):
    db.expire_all()
    return db.get(model, key)


# ---------------------------------------------------------------- plafond du cours
def test_views_never_push_the_price_above_three_times_its_base(product, db):
    pid = product(price=299)
    assert client.get(f"/api/products/{pid}").json()["price"] == 300.0
    rl.limiter.reset()  # nouvelle fenêtre : la hausse serait de nouveau permise… sans le plafond
    assert client.get(f"/api/products/{pid}").json()["price"] == 300.0
    assert db.query(m.PriceHistory).count() == 1  # aucune ligne pour une « hausse » nulle


def test_purchases_are_capped_too(make_user, product, db):
    pid = product(price=300)
    assert order(make_user(), pid, payment_method="card_simulated",
                 card={"number": "4242424242424242"}).status_code == 201
    assert reload(db, m.Product, pid).price == Decimal("300.00")


def test_editor_can_still_set_a_higher_price_by_hand(make_user, product):
    pid = product()
    r = client.patch(f"/api/products/{pid}", json={"price": 500}, headers=hdr(make_user("editor")))
    assert r.json()["price"] == 500.0
    assert pricing.price_cap(m.Product(base_price=100)) == Decimal("300.00")


# ---------------------------------------------------------------- trocs
def test_a_barter_covers_at_most_twenty_items(make_user, product):
    r = order(make_user(), product(), qty=shop.MAX_BARTER_UNITS + 1, **BARTER)
    assert r.status_code == 422 and "20 articles" in r.json()["detail"]
    assert order(make_user(email="b@zone-franche.org"), product(stock=50), qty=20, **BARTER).status_code == 201


def test_an_account_has_at_most_two_pending_barters(make_user, product, db):
    uid, pid = make_user(), product()
    first = order(uid, pid, **BARTER).json()
    assert order(uid, pid, **BARTER).status_code == 201
    r = order(uid, pid, **BARTER)
    assert r.status_code == 409 and "trocs en attente" in r.json()["detail"]
    assert reload(db, m.Product, pid).stock == 98  # le 3e troc n'a rien réservé
    # Une fois le premier troc tranché, une place se libère
    staff = make_user("editor", email="e@zone-franche.org")
    assert client.post(f"/api/barters/{first['barter']['id']}/refuse", headers=hdr(staff)).status_code == 200
    assert order(uid, pid, **BARTER).status_code == 201


def test_a_barter_left_unanswered_for_48_hours_expires_and_frees_the_stock(make_user, product, db):
    uid, pid = make_user(), product(stock=10)
    placed = order(uid, pid, qty=4, **BARTER).json()
    assert reload(db, m.Product, pid).stock == 6
    barter = db.get(m.BarterTransaction, placed["barter"]["id"])
    barter.created_at = shop.utcnow() - shop.BARTER_TTL - timedelta(minutes=1)
    db.commit()

    listed = client.get("/api/barters", headers=hdr(make_user("editor", email="e@zone-franche.org"))).json()
    assert listed[0]["status"] == "refused" and listed[0]["order_status"] == "cancelled"
    assert reload(db, m.Product, pid).stock == 10


def test_a_recent_barter_does_not_expire(make_user, product, db):
    uid, pid = make_user(), product()
    order(uid, pid, **BARTER)
    assert shop.expire_stale_barters(db, force=True) == 0


# ---------------------------------------------------------------- télégraphe
@pytest.fixture
def editor(make_user):
    return make_user("editor", email="e@zone-franche.org")


def test_telegraph_closes_when_no_auth_message_arrives(editor, monkeypatch):
    monkeypatch.setattr(telegraph, "AUTH_TIMEOUT", 0.2)
    with client.websocket_connect("/ws/telegraphe") as ws:
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_telegraph_floods_are_capped(editor):
    with client.websocket_connect("/ws/telegraphe") as ws:
        ws.send_json({"type": "auth", "token": create_access_token(editor)})
        for i in range(rl.TELEGRAPH_USER.limit):
            ws.send_json({"content": f"message {i}"})
            assert ws.receive_json()["content"] == f"message {i}"
        ws.send_json({"content": "un de trop"})
        reply = ws.receive_json()
    assert reply["type"] == "error" and "trop de messages" in reply["detail"]


# ---------------------------------------------------------------- en-têtes et documentation
def test_every_api_response_carries_security_headers():
    for r in (client.get("/api/health"), client.get("/api/orders/FAC-0/invoice")):
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
        assert "script-src" not in r.headers["Content-Security-Policy"]  # default-src 'none' : aucun script
        assert r.headers["Cache-Control"] == "no-store"
        assert r.headers["Referrer-Policy"] == "no-referrer"


def test_invoice_html_cannot_run_scripts(make_user, product):
    uid = make_user()
    number = order(uid, product(), payment_method="card_simulated",
                   card={"number": "4242424242424242"}).json()["number"]
    r = client.get(f"/api/orders/{number}/invoice", headers=hdr(uid))
    assert r.status_code == 200 and r.headers["Content-Security-Policy"].startswith("default-src 'none'")


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_interactive_docs_are_closed_by_default(path):
    assert client.get(path).status_code == 404
