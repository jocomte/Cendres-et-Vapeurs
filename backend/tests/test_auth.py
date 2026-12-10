"""Parcours d'authentification : même contrat que le serveur de mamad (server/main.py),
appelé par le front React (src/services/authService.js)."""
from datetime import timedelta

import bcrypt
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.passwords import hash_password, verify_password
from app.main import app
from app.models import TwoFactorSession, User
from app.services import mailer, otp
from tests.conftest import PASSWORD

client = TestClient(app)
MAIL = "nina.v@zone-franche.org"


def register(name="Nina Vapeur", email=MAIL, password=PASSWORD):
    return client.post("/api/auth/register", json={"name": name, "email": email, "password": password})


def login(email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def verify(email, code):
    return client.post("/api/auth/verify-2fa", json={"email": email, "code": code})


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


# ---------- inscription ----------
def test_register_then_verify_opens_a_session(mails):
    r = register()
    assert r.status_code == 202
    assert r.json() == {"sent": True, "expires_in": 300, "mode": "console"}

    r = verify(MAIL, mails[MAIL])
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "user" and body["name"] == "Nina Vapeur"

    # Jeton lisible par le front (exp) et accepté par l'API
    payload = jwt.decode(body["token"], get_settings().secret_key, algorithms=["HS256"])
    assert payload["exp"] > payload["iat"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200 and me.json()["email"] == MAIL


def test_register_stores_a_scrypt_hash_never_the_password(db, mails):
    register()
    user = db.scalar(select(User).where(User.email == MAIL))
    assert user.password_hash.startswith("scrypt$") and PASSWORD not in user.password_hash
    assert user.role.code == "user"


def test_register_email_is_case_insensitive(mails, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "otp_resend_cooldown", 0)  # pas de délai entre deux télégrammes
    assert register(email="Nina.V@Zone-Franche.org").status_code == 202
    assert register(email=MAIL).status_code == 202  # reprend l'inscription en attente, sans doublon
    assert db.query(User).filter(User.email == MAIL).count() == 1


def test_register_on_a_taken_address_reveals_nothing(mails, make_user, db):
    """Même réponse qu'une vraie inscription (on ne révèle pas les comptes), mais aucun code ne part
    et le compte existant reste intact."""
    uid = make_user(email=MAIL)
    r = register(name="Usurpateur", password="AutreMotDePasse9")
    assert r.status_code == 202 and r.json()["sent"] is True
    assert mails == {}
    user = db.get(User, uid)
    assert user.display_name != "Usurpateur" and verify_password(PASSWORD, user.password_hash)


@pytest.mark.parametrize("password,detail", [
    ("court1", "mot de passe trop court (8 caractères minimum)."),
    ("sanschiffre", "le mot de passe doit contenir au moins une lettre et un chiffre."),
])
def test_register_password_rules(mails, password, detail):
    r = register(password=password)
    assert r.status_code == 422 and r.json()["detail"] == detail


def test_register_rejects_names_that_become_blank_after_trimming(mails):
    r = register(name="   ")
    assert r.status_code == 422 and r.json()["detail"] == "nom requis (2 à 40 caractères)."


def test_register_invalid_email(mails):
    r = register(email="pas-une-adresse")
    assert r.status_code == 422 and r.json()["detail"] == "adresse invalide."


def test_register_reserved_admin_email(mails, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_email", MAIL)
    assert register().status_code == 202 and mails == {}


def test_register_mail_failure_leaves_a_retakeable_pending_account(db, monkeypatch, mails):
    """L'e-mail part après la réponse (sinon sa lenteur révélerait les comptes) : un échec SMTP ne renvoie
    plus de 502, mais le code est retiré et une nouvelle inscription repart aussitôt."""
    monkeypatch.setattr(get_settings(), "otp_resend_cooldown", 0)
    def boom(to, code):
        raise mailer.MailError("serveur SMTP injoignable")
    monkeypatch.setattr(mailer, "send_otp", boom)
    assert register().status_code == 202
    user = db.scalar(select(User).where(User.email == MAIL))
    assert user is not None and user.is_active is False
    assert db.query(TwoFactorSession).count() == 0
    monkeypatch.setattr(mailer, "send_otp", lambda to, code: mails.__setitem__(to, code))
    assert register().status_code == 202 and verify(MAIL, mails[MAIL]).status_code == 200


# ---------- connexion ----------
def test_login_with_seeded_bcrypt_account(mails, make_user):
    """Les comptes de database/mysql/seed.sql sont hachés en bcrypt."""
    seeded = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
    make_user(role="editor", email="lise.c@zone-franche.org", password_hash=seeded)
    assert login("lise.c@zone-franche.org").status_code == 202
    r = verify("lise.c@zone-franche.org", mails["lise.c@zone-franche.org"])
    assert r.status_code == 200 and r.json()["role"] == "editor"


def test_login_with_account_created_by_mamads_server(mails, make_user):
    """Format scrypt$sel$empreinte de server/users.py."""
    make_user(email=MAIL, password_hash=hash_password(PASSWORD))
    assert login(MAIL).status_code == 202


@pytest.mark.parametrize("email,password", [(MAIL, "MauvaisPass9"), ("inconnu@zone-franche.org", PASSWORD)])
def test_login_failure_never_reveals_if_account_exists(mails, make_user, email, password):
    make_user(email=MAIL)
    r = login(email, password)
    assert r.status_code == 401 and r.json()["detail"] == "adresse ou mot de passe incorrect."
    assert mails == {}


def test_deactivated_account_cannot_login(mails, make_user):
    make_user(email=MAIL, active=False)
    assert login(MAIL).status_code == 401


def test_login_updates_last_login(db, mails, make_user):
    uid = make_user(email=MAIL)
    login(MAIL)
    verify(MAIL, mails[MAIL])
    db.expire_all()
    assert db.get(User, uid).last_login_at is not None


# ---------- code 2FA ----------
def test_code_is_stored_hashed(db, mails, make_user):
    make_user(email=MAIL)
    login(MAIL)
    ch = db.scalar(select(TwoFactorSession))
    assert ch.code_hash != mails[MAIL] and len(ch.code_hash) == 64
    assert ch.expires_at - ch.created_at == timedelta(seconds=300)


def test_code_can_be_used_only_once(mails, make_user):
    make_user(email=MAIL)
    login(MAIL)
    code = mails[MAIL]
    assert verify(MAIL, code).status_code == 200
    assert verify(MAIL, code).status_code == 401


def test_five_wrong_codes_then_429(mails, make_user):
    make_user(email=MAIL)
    login(MAIL)
    bad = wrong(mails[MAIL])
    for _ in range(5):
        r = verify(MAIL, bad)
        assert r.status_code == 401 and r.json()["detail"] == "code invalide ou expiré."
    r = verify(MAIL, mails[MAIL])  # même le bon code est refusé : il faut en redemander un
    assert r.status_code == 429 and r.json()["detail"] == "trop d'essais, demandez un nouveau code."


def test_expired_code_refused(db, mails, make_user):
    make_user(email=MAIL)
    login(MAIL)
    ch = db.scalar(select(TwoFactorSession))
    ch.created_at -= timedelta(minutes=10)
    ch.expires_at -= timedelta(minutes=10)
    db.commit()
    assert verify(MAIL, mails[MAIL]).status_code == 401


def test_code_format_is_validated(mails):
    r = verify(MAIL, "12ab")
    assert r.status_code == 422 and r.json()["detail"] == "code à 6 chiffres attendu."


# ---------- renvoi du code ----------
def test_resend_is_rate_limited(mails, make_user):
    make_user(email=MAIL)
    login(MAIL)
    r = client.post("/api/auth/resend", json={"email": MAIL})
    assert r.status_code == 429 and "réessayez dans" in r.json()["detail"]
    assert login(MAIL).status_code == 429  # pas de contournement par l'étape 1


def test_resend_replaces_the_previous_code(mails, make_user, monkeypatch):
    make_user(email=MAIL)
    login(MAIL)
    first = mails[MAIL]
    monkeypatch.setattr(get_settings(), "otp_resend_cooldown", 0)
    assert client.post("/api/auth/resend", json={"email": MAIL}).status_code == 202
    second = mails[MAIL]
    if first != second:
        assert verify(MAIL, first).status_code == 401  # seul le dernier code est valable
    assert verify(MAIL, second).status_code == 200


def test_resend_without_pending_login_is_404(mails, make_user):
    make_user(email=MAIL)
    r = client.post("/api/auth/resend", json={"email": MAIL})
    assert r.status_code == 202 and r.json()["sent"] is True and mails == {}  # rien en cours : même réponse, rien ne part


# ---------- administrateur du .env ----------
def test_admin_from_env_is_provisioned(db, monkeypatch, make_user):
    from app.services import accounts
    s = get_settings()
    monkeypatch.setattr(s, "admin_email", "Chef@Zone-Franche.org")
    monkeypatch.setattr(s, "admin_password", "AdminPass1")
    make_user(role="user", email="chef@zone-franche.org")  # compte existant : il est promu

    accounts.ensure_admin(db)
    db.expire_all()
    admin = db.scalar(select(User).where(User.email == "chef@zone-franche.org"))
    assert admin.role.code == "admin" and verify_password("AdminPass1", admin.password_hash)


def test_utcnow_is_naive_utc():
    assert otp.utcnow().tzinfo is None
