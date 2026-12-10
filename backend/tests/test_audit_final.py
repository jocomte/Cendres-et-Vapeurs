"""Analyse finale de sécurité (#19) : stock non vidable, codes promo non devinables par le panier,
comptes non révélés par le temps de réponse ni par les refus, noms réservés, base non remplissable."""
import time

import pytest
from fastapi.testclient import TestClient

import app.models as m
from app.core import ratelimit as rl
from app.core.config import get_settings
from app.main import app
from app.routers import auth
from app.services import shop
from tests.authtokens import token_for
from tests.conftest import PASSWORD

client = TestClient(app)
CARD = {"card": {"number": "4242424242424242"}}


def hdr(uid):
    return {"Authorization": f"Bearer {token_for(uid)}"}


@pytest.fixture
def product(db):
    def _p(stock=500, price=10):
        p = m.Product(name=f"Masque {stock}-{price}-{time.perf_counter_ns()}", category="Survie", base_price=price,
                      price=price, previous_price=price, stock=stock)
        db.add(p)
        db.commit()
        return p.id
    return _p


def buy(uid, pid, qty, **extra):
    return client.post("/api/orders", json={"items": [{"product_id": pid, "quantity": qty}], **CARD, **extra},
                       headers=hdr(uid))


# ---------------------------------------------------------------- 1. stock
def test_one_order_holds_at_most_thirty_items(make_user, product):
    r = buy(make_user(), product(), 31)
    assert r.status_code == 422 and "30 articles" in r.json()["detail"]


def test_one_account_cannot_empty_the_shop(make_user, product, db):
    uid, pid = make_user(), product(stock=500)
    assert buy(uid, pid, 30).status_code == 201
    assert buy(uid, pid, 30).status_code == 201
    r = buy(uid, pid, 1)
    assert r.status_code == 429 and "60 articles par 24 h" in r.json()["detail"]
    db.expire_all()
    assert db.get(m.Product, pid).stock == 440


def test_cancelled_orders_free_the_daily_allowance(make_user, product):
    uid, pid, editor = make_user(), product(), make_user("editor")
    number = buy(uid, pid, 30).json()["number"]
    buy(uid, pid, 30)
    assert client.patch(f"/api/orders/{number}/status", json={"status": "cancelled"},
                        headers=hdr(editor)).status_code == 200
    assert buy(uid, pid, 30).status_code == 201


def test_orders_per_hour_are_capped(make_user, product):
    uid, pid = make_user(), product()
    codes = [buy(uid, pid, 1).status_code for _ in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


def test_the_allowance_is_per_account(make_user, product):
    pid = product()
    a, b = make_user(email="a@zone-franche.org"), make_user(email="b@zone-franche.org")
    buy(a, pid, 30), buy(a, pid, 30)
    assert buy(b, pid, 30).status_code == 201


# ---------------------------------------------------------------- 2. codes promo
def test_the_cart_does_not_let_you_guess_promo_codes(make_user, product):
    uid = make_user()
    client.post("/api/cart/items", json={"product_id": product(), "quantity": 1}, headers=hdr(uid))
    codes = [client.post("/api/cart/discount", json={"code": f"FAUX{i}"}, headers=hdr(uid)).status_code
             for i in range(21)]
    assert codes[:20] == [404] * 20 and codes[20] == 429


def test_paying_does_not_let_you_guess_promo_codes(make_user, product):
    uid, pid = make_user(), product()
    codes = [buy(uid, pid, 1, discount_code=f"FAUX{i}").status_code for i in range(21)]
    assert codes[:20] == [404] * 20 and codes[20] == 429


# ---------------------------------------------------------------- 3. comptes non révélés
def test_login_spends_the_same_hashing_time_for_an_unknown_address(make_user, monkeypatch):
    checked = []
    real = auth.verify_password
    monkeypatch.setattr(auth, "verify_password", lambda pwd, stored: checked.append(stored) or real(pwd, stored))
    make_user(email="connu@zone-franche.org")
    client.post("/api/auth/login", json={"email": "connu@zone-franche.org", "password": "Mauvais123"})
    client.post("/api/auth/login", json={"email": "inconnu@zone-franche.org", "password": "Mauvais123"})
    assert len(checked) == 2 and checked[1] == auth.DUMMY_HASH  # un vrai calcul scrypt dans les deux cas


def test_codes_are_mailed_after_the_answer(make_user, monkeypatch):
    """Un envoi SMTP lent ne doit pas retarder la réponse (sinon le chronomètre révèle les comptes)."""
    order = []
    monkeypatch.setattr(auth.mailer, "send_otp", lambda to, code: order.append("mail"))
    real_sent = auth._sent
    monkeypatch.setattr(auth, "_sent", lambda: order.append("réponse") or real_sent())
    make_user(email="connu@zone-franche.org")
    assert client.post("/api/auth/forgot-password", json={"email": "connu@zone-franche.org"}).status_code == 202
    assert order == ["réponse", "mail"]


def test_registering_a_taken_or_free_address_answers_alike(make_user, mails):
    make_user(email="pris@zone-franche.org")
    body = lambda e: {"name": "Nina Vapeur", "email": e, "password": PASSWORD}  # noqa: E731
    taken = [client.post("/api/auth/register", json=body("pris@zone-franche.org")) for _ in range(2)]
    rl.limiter.reset()
    free = [client.post("/api/auth/register", json=body("libre@zone-franche.org")) for _ in range(2)]
    assert [(r.status_code, r.json()) for r in taken] == [(r.status_code, r.json()) for r in free]
    assert taken[1].status_code == 429  # délai de 30 s compté pour toute adresse


def test_login_right_after_a_password_reset_is_not_blocked(make_user, mails):
    make_user(email="u@zone-franche.org")
    client.post("/api/auth/forgot-password", json={"email": "u@zone-franche.org"})
    client.post("/api/auth/reset-password",
                json={"email": "u@zone-franche.org", "code": mails["u@zone-franche.org"], "password": "Nouveau123"})
    assert client.post("/api/auth/login", json={"email": "u@zone-franche.org", "password": "Nouveau123"}).status_code == 202


# ---------------------------------------------------------------- 4. noms réservés
@pytest.mark.parametrize("name", ["Moniteur", "  moniteur ", "Système", "ALERTE rouge", "Bureau de Poste",
                                  "Le moniteur d'air", "Administrateur"])
def test_system_names_cannot_be_taken(name, mails):
    r = client.post("/api/auth/register", json={"name": name, "email": "x@zone-franche.org", "password": PASSWORD})
    assert r.status_code == 422 and "réservé" in r.json()["detail"]


def test_ordinary_names_are_still_free(mails):
    r = client.post("/api/auth/register", json={"name": "Monique Teur", "email": "x@zone-franche.org",
                                                "password": PASSWORD})
    assert r.status_code == 202


# ---------------------------------------------------------------- 5. base non remplissable
def test_api_requests_are_capped_per_ip():
    codes = [client.get("/api/events?month=2026-12").status_code for _ in range(rl.API_IP.limit + 1)]
    assert codes[-2] == 200 and codes[-1] == 429


def test_toggling_a_like_writes_the_journal_once(make_user, product, db):
    uid, pid = make_user(), product()
    for _ in range(5):
        client.post(f"/api/products/{pid}/like", headers=hdr(uid))
        client.delete(f"/api/products/{pid}/like", headers=hdr(uid))
    assert db.query(m.SurvivorJournalLog).filter(m.SurvivorJournalLog.message.like("a voté pour%")).count() == 1


def test_polled_reads_are_not_written_to_the_access_log(db):
    if not get_settings().access_log_enabled:
        pytest.skip("journal d'accès désactivé")
    for _ in range(3):
        client.get("/api/products")
        client.get("/api/logs")
    assert db.query(m.AccessLog).count() == 0


def test_shop_limits_are_consistent():
    assert shop.MAX_BARTER_UNITS <= shop.MAX_UNITS_PER_ORDER <= shop.MAX_UNITS_PER_DAY
