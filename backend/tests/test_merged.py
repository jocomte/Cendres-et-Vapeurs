"""Fonctionnalités reprises du serveur de mamad et de la branche planning, sur le socle d'Ilija.
Vérifie surtout le CONTRAT du front React (src/services/mappers.js de la branche mamadou)."""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.models as m
from tests.authtokens import token_for
from app.main import app
from app.core.ratelimit import limiter
from app.routers import colony
from app.services import mailer, pricing
from tests.conftest import PASSWORD

client = TestClient(app)


def hdr(uid):
    return {"Authorization": f"Bearer {token_for(uid)}"}


@pytest.fixture
def product(db):
    def _p(name="Masque", price=50, stock=10):
        p = m.Product(name=name, category="Survie", base_price=price, price=price, previous_price=price, stock=stock)
        db.add(p); db.commit()
        return p.id
    return _p


@pytest.fixture(autouse=True)
def _reset_contact_cooldown():
    colony._last_sent.clear()


def journal(db):
    db.expire_all()
    return [e.message for e in db.query(m.SurvivorJournalLog).order_by(m.SurvivorJournalLog.id)]


# ------------------------------------------------------------------ récupération de compte
def test_login_code_then_verify(make_user, mails, db):
    make_user(email="u@zone-franche.org")
    assert client.post("/api/auth/login-code", json={"email": "u@zone-franche.org"}).status_code == 202
    r = client.post("/api/auth/verify-2fa", json={"email": "u@zone-franche.org", "code": mails["u@zone-franche.org"]})
    assert r.status_code == 200 and r.json()["role"] == "user"
    assert any("2FA validée" in e for e in journal(db))


def test_unknown_address_gets_the_same_answer(mails, make_user):
    make_user(email="connu@zone-franche.org")
    for route in ("login-code", "forgot-password"):
        answers = []
        for email in ("connu@zone-franche.org", "personne@zone-franche.org"):
            first = client.post(f"/api/auth/{route}", json={"email": email})
            again = client.post(f"/api/auth/{route}", json={"email": email})  # délai de 30 s : 429 pour les deux
            answers.append((first.status_code, first.json(), again.status_code))
        assert answers[0] == answers[1] and answers[0][0] == 202 and answers[0][2] == 429
        limiter.reset()
    assert set(mails) == {"connu@zone-franche.org"}


def test_forgot_then_reset_password(make_user, mails):
    make_user(email="u@zone-franche.org")
    client.post("/api/auth/forgot-password", json={"email": "u@zone-franche.org"})
    code = mails["u@zone-franche.org"]
    weak = client.post("/api/auth/reset-password", json={"email": "u@zone-franche.org", "code": code, "password": "court"})
    assert weak.status_code == 422
    r = client.post("/api/auth/reset-password", json={"email": "u@zone-franche.org", "code": code, "password": "Nouveau123"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert client.post("/api/auth/login", json={"email": "u@zone-franche.org", "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "u@zone-franche.org", "password": "Nouveau123"}).status_code == 202


def test_reset_code_cannot_open_a_session_and_vice_versa(make_user, mails):
    make_user(email="u@zone-franche.org")
    client.post("/api/auth/forgot-password", json={"email": "u@zone-franche.org"})
    reset_code = mails["u@zone-franche.org"]
    assert client.post("/api/auth/verify-2fa", json={"email": "u@zone-franche.org", "code": reset_code}).status_code == 401


def test_login_code_cannot_reset_password(make_user, mails, db):
    make_user(email="u@zone-franche.org")
    client.post("/api/auth/login-code", json={"email": "u@zone-franche.org"})
    r = client.post("/api/auth/reset-password",
                    json={"email": "u@zone-franche.org", "code": mails["u@zone-franche.org"], "password": "Nouveau123"})
    assert r.status_code == 401


# ------------------------------------------------------------------ gestion des rôles
def test_users_list_for_staff_only(make_user):
    uid, editor = make_user(), make_user(role="editor", email="e@zone-franche.org")
    assert client.get("/api/users", headers=hdr(uid)).status_code == 403
    rows = client.get("/api/users", headers=hdr(editor)).json()
    assert [r["role"] for r in rows] == ["editor", "user"]  # rôle le plus haut d'abord
    assert set(rows[0]) >= {"id", "display_name", "email", "role", "two_factor_enabled", "last_login_at"}


def test_change_role_rules(make_user, db):
    uid, editor = make_user(), make_user(role="editor", email="e@zone-franche.org")
    admin = make_user(role="admin", email="a@zone-franche.org")
    assert client.patch(f"/api/users/{uid}/role", json={"role": "editor"}, headers=hdr(editor)).status_code == 403
    assert client.patch(f"/api/users/{uid}/role", json={"role": "roi"}, headers=hdr(admin)).status_code == 422
    assert client.patch(f"/api/users/{admin}/role", json={"role": "user"}, headers=hdr(admin)).status_code == 403
    assert client.patch("/api/users/999/role", json={"role": "user"}, headers=hdr(admin)).status_code == 404
    r = client.patch(f"/api/users/{uid}/role", json={"role": "editor"}, headers=hdr(admin))
    assert r.status_code == 200 and r.json()["role"] == "editor"
    assert client.get("/api/telegraphe/messages", headers=hdr(uid)).status_code == 200  # effet immédiat


# ------------------------------------------------------------------ bourse du cuivre
def test_viewing_a_product_raises_its_price(product, db):
    pid = product(price=100)
    r = client.get(f"/api/products/{pid}").json()
    assert 101 <= r["price"] <= 104 and r["previous_price"] == 100
    assert db.query(m.PriceHistory).one().reason == "view"


def test_purchase_raises_price_by_4_percent_but_bills_the_old_price(make_user, product, db):
    pid = product(price=100)
    r = client.post("/api/orders", json={"items": [{"product_id": pid, "quantity": 1}]}, headers=hdr(make_user()))
    assert r.json()["total"] == 100.0
    db.expire_all()
    assert db.get(m.Product, pid).price == Decimal("104.00")
    assert db.query(m.PriceHistory).one().reason == "purchase"


def test_market_drift_pulls_prices_back_toward_base(product, db):
    pid = product(price=100)
    db.query(m.Product).filter_by(id=pid).update({"price": 160}); db.commit()
    for _ in range(20):
        pricing.market_drift(db, force=True)
    db.expire_all()
    assert 60 <= db.get(m.Product, pid).price < 160


def test_editor_restocks_and_resets_price(make_user, product, db):
    pid = product(price=100)
    uid, editor = make_user(), make_user(role="editor", email="e@zone-franche.org")
    assert client.patch(f"/api/products/{pid}", json={"stock": 50}, headers=hdr(uid)).status_code == 403
    r = client.patch(f"/api/products/{pid}", json={"stock": 50, "price": 80}, headers=hdr(editor)).json()
    assert r["stock"] == 50 and r["price"] == 80.0 and r["previous_price"] == 100.0
    assert db.query(m.PriceHistory).one().reason == "manual"
    assert any("réapprovisionné" in e for e in journal(db))


def test_editor_creates_and_archives_products(make_user, product):
    editor = make_user(role="editor", email="e@zone-franche.org")
    body = {"name": "Lampe à carbure", "category": "Outils", "base_price": 12.5, "stock": 3}
    r = client.post("/api/products", json=body, headers=hdr(editor))
    assert r.status_code == 201 and r.json()["price"] == 12.5
    assert client.post("/api/products", json=body, headers=hdr(editor)).status_code == 409
    pid = r.json()["id"]
    assert client.delete(f"/api/products/{pid}", headers=hdr(editor)).status_code == 204
    assert client.get(f"/api/products/{pid}").status_code == 404
    assert "Lampe à carbure" not in [p["name"] for p in client.get("/api/products").json()]


def test_like_answer_has_likes_and_liked(make_user, product):
    pid = product()
    r = client.post(f"/api/products/{pid}/like", headers=hdr(make_user())).json()
    assert r["likes"] == 1 and r["liked"] is True


# ------------------------------------------------------------------ remises et commandes (contrat du front)
def test_promo_validate_has_front_fields(make_user, db):
    db.add(m.Discount(code="ASH10", discount_type="percent", value=10)); db.commit()
    r = client.post("/api/promos/validate", json={"code": "ash10"}, headers=hdr(make_user())).json()
    assert r["code"] == "ASH10" and r["discount_type"] == "percent" and r["value"] == 10.0


def test_order_has_front_fields_and_discount_code(make_user, product, db):
    db.add(m.Discount(code="FIX5", discount_type="fixed", value=5)); db.commit()
    pid = product(price=10)
    r = client.post("/api/orders", headers=hdr(make_user()), json={
        "items": [{"product_id": pid, "quantity": 3}], "discount_code": "FIX5", "payment_method": "card_simulated"})
    order = r.json()
    assert r.status_code == 201 and order["number"].startswith("FAC-")
    assert order["items"] == 3 and order["client"] == "User" and order["status"] == "paid"
    assert order["subtotal"] == 30.0 and order["discount_amount"] == 5.0 and order["total"] == 25.0
    assert order["discount_code"] == "FIX5"
    assert order["lines"] == [{"product_id": pid, "name": "Masque", "category": "Survie", "quantity": 3,
                               "unit_price": 10.0, "line_total": 30.0}]


def test_invoice_by_number_needs_the_token_in_the_header(make_user, product):
    uid, other = make_user(), make_user(email="u2@zone-franche.org")
    editor = make_user(role="editor", email="e@zone-franche.org")
    number = client.post("/api/orders", json={"items": [{"product_id": product(), "quantity": 1}]},
                         headers=hdr(uid)).json()["number"]
    url = f"/api/orders/{number}/invoice"
    r = client.get(url, headers=hdr(uid))
    assert r.status_code == 200 and number in r.text and "Cu" in r.text
    assert client.get(url, headers=hdr(editor)).status_code == 200
    assert client.get(url, headers=hdr(other)).status_code == 404
    assert client.get(url).status_code == 401
    # Le jeton dans l'URL n'est plus accepté : il finissait dans les journaux et l'historique
    assert client.get(f"{url}?token={token_for(uid)}").status_code == 401
    assert client.get(f"{url}.pdf?token={token_for(uid)}").status_code == 401
    assert client.get(f"{url}.pdf", headers=hdr(uid)).status_code == 200


# ------------------------------------------------------------------ télégraphe (WebSocket)
def test_telegraph_requires_token_and_editor_role(make_user):
    uid = make_user()
    for token, code in (("", 4401), ("faux", 4401), (token_for(uid), 4403)):
        with client.websocket_connect("/ws/telegraphe") as ws:
            ws.send_json({"type": "auth", "token": token})
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == code


def test_telegraph_ignores_a_token_in_the_url(make_user):
    """Le jeton passe dans le premier message, jamais dans l'URL (journaux, historique)."""
    editor = make_user(role="editor", email="e@zone-franche.org")
    with client.websocket_connect(f"/ws/telegraphe?token={token_for(editor)}") as ws:
        ws.send_json({"content": "sans authentification"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_telegraph_message_is_saved_and_broadcast(make_user):
    editor = make_user(role="editor", email="e@zone-franche.org")
    with client.websocket_connect("/ws/telegraphe") as ws:
        ws.send_json({"type": "auth", "token": token_for(editor)})
        ws.send_json({"content": "  Convoi en route  ", "display_name": "Usurpateur"})
        msg = ws.receive_json()
    assert msg["content"] == "Convoi en route" and msg["display_name"] == "Editor"
    assert msg["role_label"] == "Éditeur"
    history = client.get("/api/telegraphe/messages", headers=hdr(editor)).json()
    assert [h["content"] for h in history] == ["Convoi en route"]


# ------------------------------------------------------------------ moniteur d'air
def test_air_stream_and_controls(make_user, db):
    with client.websocket_connect("/ws/air") as ws:
        first = ws.receive_json()
    assert first["type"] == "init" and len(first["hist"]) == 48 and first["threshold"] == 75
    assert client.post("/api/air/spike").status_code == 401
    assert client.post("/api/air/spike", headers=hdr(make_user())).json()["threshold"] == 75
    assert any("éruption" in e for e in journal(db))


# ------------------------------------------------------------------ planning
def test_events_crud_and_front_shape(make_user):
    uid, editor = make_user(), make_user(role="editor", email="e@zone-franche.org")
    body = {"type": "conseil", "date": "2026-12-15"}  # noms de la branche planning
    assert client.post("/api/events", json=body, headers=hdr(uid)).status_code == 403
    r = client.post("/api/events", json=body, headers=hdr(editor))
    assert r.status_code == 201
    event = r.json()
    assert event["event_type"] == "conseil" and event["event_date"] == "2026-12-15"
    assert event["event_time"] == "15:00" and event["title"] == "Séance du Grand Conseil"
    r = client.put(f"/api/events/{event['id']}", headers=hdr(editor),
                   json={"event_type": "alerte", "event_date": "2026-12-16", "event_time": "18:30", "title": "Exercice"})
    assert r.json()["event_time"] == "18:30" and r.json()["title"] == "Exercice"
    assert [e["event_date"] for e in client.get("/api/events?month=2026-12").json()] == ["2026-12-16"]
    assert client.get("/api/events?month=2027-01").json() == []
    assert client.delete(f"/api/events/{event['id']}", headers=hdr(editor)).status_code == 204
    assert client.get("/api/events?month=2026-13").status_code == 422


def test_notes_upsert_and_ownership(make_user, db):
    uid, other = make_user(), make_user(email="u2@zone-franche.org")
    admin = make_user(role="admin", email="a@zone-franche.org")
    note = {"note_date": "2026-12-09", "shift": "matin", "content": "Filtres changés."}
    assert client.post("/api/notes", json=note).status_code == 401
    first = client.post("/api/notes", json=note, headers=hdr(uid)).json()
    again = client.post("/api/notes", json={**note, "content": "Filtres changés, RAS."}, headers=hdr(uid)).json()
    assert again["id"] == first["id"] and again["content"] == "Filtres changés, RAS."
    assert db.query(m.ShiftNote).count() == 1
    listed = client.get("/api/notes?month=2026-12", headers=hdr(other)).json()
    assert listed[0]["author"] == "User" and listed[0]["note_date"] == "2026-12-09" and listed[0]["mine"] is False
    nid = first["id"]
    assert client.put(f"/api/notes/{nid}", json={"content": "Piraté"}, headers=hdr(other)).status_code == 403
    assert client.put(f"/api/notes/{nid}", json={"content": "Vu par l'admin."}, headers=hdr(admin)).status_code == 200
    assert client.put(f"/api/notes/{nid}", json={"content": "   "}, headers=hdr(uid)).status_code == 422
    assert client.delete(f"/api/notes/{nid}", headers=hdr(other)).status_code == 403
    assert client.delete(f"/api/notes/{nid}", headers=hdr(uid)).status_code == 204


# ------------------------------------------------------------------ bureau de poste et journal
def test_contact_form(monkeypatch, db):
    sent = []
    monkeypatch.setattr(mailer, "send_contact", lambda *a: sent.append(a))
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "contact_to", "comptoir@zone-franche.org")
    body = {"name": "Nina", "mail": "nina@zone-franche.org", "subj": "Ravitaillement", "msg": "Il manque des filtres."}
    assert client.post("/api/contact", json={**body, "subj": "Spam"}).status_code == 422
    r = client.post("/api/contact", json=body)
    assert r.status_code == 202 and r.json()["id"].startswith("msg_")
    assert sent[0][0] == "comptoir@zone-franche.org" and sent[0][2] == "nina@zone-franche.org"
    assert client.post("/api/contact", json=body).status_code == 429  # anti-spam
    logs = client.get("/api/logs").json()
    assert logs[0]["actor_label"] == "Bureau de poste" and logs[0]["kind"] == "info"
    assert "« Nina » (nom non vérifié)" in logs[0]["message"]
    assert set(logs[0]) == {"id", "actor_label", "message", "kind", "created_at"}


# ------------------------------------------------------------------ journal d'accès (#6)
def test_access_log_records_api_requests_without_query_string(make_user, product, db):
    uid = make_user()
    client.get("/api/orders", headers=hdr(uid))
    client.get("/api/orders/FAC-0/invoice?token=secret")
    client.get("/api/health")
    client.get("/api/products")  # relu toutes les 4 s par le front : pas journalisé
    db.expire_all()
    rows = db.query(m.AccessLog).order_by(m.AccessLog.id).all()
    assert [(r.method, r.path, r.status_code, r.user_id) for r in rows] == [
        ("GET", "/api/orders", 200, uid),
        ("GET", "/api/orders/FAC-0/invoice", 401, None),
    ]


def test_invoice_has_paid_stamp_and_embed_version(make_user, product):
    uid = make_user()
    number = client.post("/api/orders", json={"items": [{"product_id": product(), "quantity": 1}]},
                         headers=hdr(uid)).json()["number"]
    full = client.get(f"/api/orders/{number}/invoice", headers=hdr(uid)).text
    embed = client.get(f"/api/orders/{number}/invoice?embed=true", headers=hdr(uid)).text
    assert "PAYÉ" in full and "PAYÉ" in embed
    assert "<button" in full and "<button" not in embed and "background:transparent" in embed
    assert client.get(f"/api/orders/{number}/invoice.pdf", headers=hdr(uid)).content.startswith(b"%PDF")
