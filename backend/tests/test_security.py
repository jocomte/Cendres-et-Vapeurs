"""Protections contre les attaques (#19) : clé de signature, force brute, bombardement d'e-mails,
emballement de la bourse du cuivre, adresse IP réelle derrière le proxy de Vite."""
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

import app.models as m
from app.core import ratelimit as rl
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.main import app
from tests.conftest import PASSWORD

client = TestClient(app)
MAIL = "cible@zone-franche.org"


def hdr(uid):
    return {"Authorization": f"Bearer {create_access_token(uid)}"}


def login(email=MAIL, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


@pytest.fixture
def no_cooldown(monkeypatch):
    """Supprime le délai de 30 s entre deux codes, pour atteindre les autres plafonds."""
    monkeypatch.setattr(get_settings(), "otp_resend_cooldown", 0)


# ---------------------------------------------------------------- clé de signature des jetons
@pytest.mark.parametrize("key", ["change-me", "", "  CHANGE-ME ", "secret", "trop-courte-0123456789"])
@pytest.mark.parametrize("env", ["dev", "prod"])
def test_weak_secret_key_is_refused_in_every_environment(key, env):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, app_env=env, secret_key=key)


def test_strong_secret_key_is_accepted():
    assert Settings(_env_file=None, secret_key="x" * 32).secret_key == "x" * 32


# ---------------------------------------------------------------- force brute sur la connexion
def test_five_wrong_passwords_lock_the_account_even_for_the_right_one(make_user, mails):
    make_user(email=MAIL)
    for _ in range(5):
        assert login(password="Mauvais1234").status_code == 401
    r = login()
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    assert "mots de passe erronés" in r.json()["detail"]
    assert MAIL not in mails  # aucun code envoyé pendant le blocage


def test_unknown_address_is_locked_the_same_way():
    """Sinon le blocage révélerait quelles adresses ont un compte."""
    for _ in range(5):
        assert login("inconnu@zone-franche.org").status_code == 401
    assert login("inconnu@zone-franche.org").status_code == 429


def test_lock_is_per_account(make_user, mails):
    make_user(email=MAIL)
    make_user(email="voisin@zone-franche.org")
    for _ in range(5):
        login(password="Mauvais1234")
    assert login("voisin@zone-franche.org").status_code == 202


def test_password_attempts_are_capped_per_ip():
    for i in range(rl.LOGIN_IP.limit):
        assert login(f"a{i}@zone-franche.org").status_code == 401
    assert login("encore@zone-franche.org").status_code == 429


# ---------------------------------------------------------------- force brute sur le code 2FA
def test_wrong_codes_are_capped_per_account_across_new_codes(make_user, mails, no_cooldown):
    """Redemander un code toutes les 30 s ne permet plus d'essayer à l'infini."""
    make_user(email=MAIL)
    tries = 0
    while tries < rl.VERIFY_FAIL_EMAIL.limit:
        assert client.post("/api/auth/login-code", json={"email": MAIL}).status_code == 202
        for _ in range(min(4, rl.VERIFY_FAIL_EMAIL.limit - tries)):
            code = f"{(int(mails[MAIL]) + 1) % 1_000_000:06d}"
            assert client.post("/api/auth/verify-2fa", json={"email": MAIL, "code": code}).status_code == 401
            tries += 1
    r = client.post("/api/auth/verify-2fa", json={"email": MAIL, "code": mails[MAIL]})
    assert r.status_code == 429 and "codes erronés" in r.json()["detail"]


def test_reset_password_codes_share_the_same_cap(make_user, mails):
    make_user(email=MAIL)
    for _ in range(rl.VERIFY_FAIL_EMAIL.limit):
        client.post("/api/auth/reset-password", json={"email": MAIL, "code": "000000", "password": "NewStrong1"})
    r = client.post("/api/auth/reset-password", json={"email": MAIL, "code": "000000", "password": "NewStrong1"})
    assert r.status_code == 429


# ---------------------------------------------------------------- bombardement d'e-mails
def test_one_address_receives_at_most_six_codes_per_hour(make_user, mails, no_cooldown):
    make_user(email=MAIL)
    for _ in range(rl.MAIL_EMAIL.limit):
        assert client.post("/api/auth/forgot-password", json={"email": MAIL}).status_code == 202
    r = client.post("/api/auth/forgot-password", json={"email": MAIL})
    assert r.status_code == 429 and "cette adresse" in r.json()["detail"]


def test_mail_requests_are_capped_per_ip_even_for_unknown_addresses():
    for i in range(rl.MAIL_REQUEST_IP.limit):
        assert client.post("/api/auth/login-code", json={"email": f"x{i}@zone-franche.org"}).status_code == 202
    assert client.post("/api/auth/login-code", json={"email": "y@zone-franche.org"}).status_code == 429


def test_global_mail_budget_protects_the_gmail_quota(make_user, mails):
    make_user(email=MAIL)
    for _ in range(rl.MAIL_GLOBAL.limit):
        rl.limiter.add(rl.MAIL_GLOBAL, "*")
    r = client.post("/api/auth/forgot-password", json={"email": MAIL})
    assert r.status_code == 429 and "saturé" in r.json()["detail"]
    assert MAIL not in mails


def test_registrations_are_capped_per_ip(mails):
    for i in range(rl.REGISTER_IP.limit):
        r = client.post("/api/auth/register", json={"name": "Nina", "email": f"n{i}@zone-franche.org",
                                                    "password": PASSWORD})
        assert r.status_code == 202
    r = client.post("/api/auth/register", json={"name": "Nina", "email": "n99@zone-franche.org", "password": PASSWORD})
    assert r.status_code == 429


def test_rejected_registration_does_not_use_the_quota(mails):
    for _ in range(rl.REGISTER_IP.limit + 2):
        r = client.post("/api/auth/register", json={"name": "Nina", "email": "n@zone-franche.org", "password": "court"})
        assert r.status_code == 422


# ---------------------------------------------------------------- boutique
@pytest.fixture
def product(db):
    p = m.Product(name="Masque", category="Survie", base_price=100, price=100, previous_price=100, stock=10)
    db.add(p)
    db.commit()
    return p.id


def test_refreshing_a_product_raises_its_price_only_once(product, db):
    first = client.get(f"/api/products/{product}").json()["price"]
    for _ in range(20):
        assert client.get(f"/api/products/{product}").json()["price"] == first
    assert db.query(m.PriceHistory).count() == 1


def test_product_views_are_capped_per_ip(product):
    for _ in range(rl.PRODUCT_VIEW_IP.limit):
        assert client.get(f"/api/products/{product}").status_code == 200
    assert client.get(f"/api/products/{product}").status_code == 429


def test_promo_codes_cannot_be_guessed_in_a_loop(make_user):
    uid = make_user()
    for i in range(rl.PROMO_USER.limit):
        r = client.post("/api/promos/validate", json={"code": f"ESSAI{i}", "subtotal": 10}, headers=hdr(uid))
        assert r.status_code != 429
    r = client.post("/api/promos/validate", json={"code": "ESSAI", "subtotal": 10}, headers=hdr(uid))
    assert r.status_code == 429
    assert client.post("/api/promos/validate", json={"code": "ESSAI", "subtotal": 10},
                       headers=hdr(make_user("editor"))).status_code != 429  # compteur par compte


# ---------------------------------------------------------------- adresse IP réelle
def _request(host, forwarded=None):
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "client": (host, 50000), "headers": headers})


def test_ip_comes_from_the_trusted_proxy_last_hop():
    # Vite ajoute l'IP réelle À LA FIN : ce qui précède a pu être écrit par le client
    assert rl.client_ip(_request("127.0.0.1", "6.6.6.6, 10.0.0.42")) == "10.0.0.42"
    assert rl.client_ip(_request("127.0.0.1")) == "127.0.0.1"


def test_untrusted_client_cannot_choose_its_ip():
    assert rl.client_ip(_request("10.0.0.42", "1.2.3.4")) == "10.0.0.42"


def test_ipv4_seen_through_an_ipv6_socket_is_normalised():
    assert rl.client_ip(_request("127.0.0.1", "::ffff:10.0.0.42")) == "10.0.0.42"


def test_limiter_window_slides(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: now[0])
    rule = rl.Rule("essai", 2, 60)
    assert rl.limiter.hit(rule, "a") == 0 and rl.limiter.hit(rule, "a") == 0
    assert rl.limiter.hit(rule, "a") == 61
    now[0] += 61
    assert rl.limiter.hit(rule, "a") == 0


def test_otp_cooldown_still_answers_with_retry_after(make_user, mails):
    make_user(email=MAIL)
    assert client.post("/api/auth/login-code", json={"email": MAIL}).status_code == 202
    r = client.post("/api/auth/login-code", json={"email": MAIL})
    assert r.status_code == 429 and 0 < int(r.headers["Retry-After"]) <= 30
