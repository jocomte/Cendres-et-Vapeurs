"""Derniers points de l'audit (#19) : inscription prouvée par e-mail, jetons révocables,
journal non usurpable, actions sur l'air limitées."""
from datetime import timedelta

import jwt
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.core.ratelimit import limiter, mail_cooldown
from app.core.security import create_access_token
from app.main import app
from app.models import TwoFactorSession, User
from app.routers import air
from app.services import mailer, otp
from tests.authtokens import token_for
from tests.conftest import PASSWORD

client = TestClient(app)
MAIL = "nina@zone-franche.org"


def register(name="Nina Vapeur", email=MAIL, password=PASSWORD):
    return client.post("/api/auth/register", json={"name": name, "email": email, "password": password})


def verify(code, email=MAIL):
    return client.post("/api/auth/verify-2fa", json={"email": email, "code": code})


def age_codes(db, seconds=60):
    """Fait comme si les codes déjà envoyés dataient d'une minute : le délai de 30 s entre deux envois est écoulé."""
    limiter.clear(mail_cooldown(), MAIL)
    for ch in db.query(TwoFactorSession).all():
        ch.created_at -= timedelta(seconds=seconds)
    db.commit()


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------- n°8 inscription
def test_a_new_account_stays_inactive_until_the_address_is_proved(mails, db):
    register()
    user = db.query(User).filter_by(email=MAIL).one()
    assert user.is_active is False
    # Sans le code, le compte ne sert à rien : ni mot de passe, ni code de connexion, ni réinitialisation
    assert client.post("/api/auth/login", json={"email": MAIL, "password": PASSWORD}).status_code == 401
    age_codes(db)
    assert client.post("/api/auth/login-code", json={"email": MAIL}).status_code == 202
    age_codes(db)
    assert client.post("/api/auth/forgot-password", json={"email": MAIL}).status_code == 202
    assert set(mails) == {MAIL}  # un seul envoi : celui de l'inscription

    assert verify(mails[MAIL]).status_code == 200
    db.expire_all()
    assert db.get(User, user.id).is_active is True


def test_squatting_someone_elses_address_no_longer_locks_them_out(mails, db):
    register(name="Squatteur", password="MotDePasseDuSquatteur1")  # l'attaquant n'a pas accès à la boîte
    mails.clear()
    age_codes(db)
    assert register(name="Nina Vapeur").status_code == 202  # la vraie titulaire s'inscrit quand même
    r = verify(mails[MAIL])
    assert r.status_code == 200 and r.json()["name"] == "Nina Vapeur"
    assert client.post("/api/auth/login", json={"email": MAIL, "password": PASSWORD}).status_code == 202


def test_a_login_code_cannot_activate_a_pending_registration(mails, make_user, db):
    register()
    user = db.query(User).filter_by(email=MAIL).one()
    code, _ = otp.new_code(db, user, None, "login")  # code d'un autre usage
    assert verify(code).status_code == 401


def test_resend_works_for_a_pending_registration(mails, db):
    register()
    age_codes(db)
    assert client.post("/api/auth/resend", json={"email": MAIL}).status_code == 202
    assert verify(mails[MAIL]).status_code == 200  # le nouveau code est bien un code d'inscription


# ---------------------------------------------------------------- n°9 révocation
def test_logout_closes_the_token_on_the_server(make_user):
    uid = make_user()
    token, other = token_for(uid), token_for(uid)
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 200
    assert client.post("/api/auth/logout", headers=bearer(token)).json() == {"ok": True}
    r = client.get("/api/auth/me", headers=bearer(token))
    assert r.status_code == 401 and "Session fermée" in r.json()["detail"]
    assert client.get("/api/auth/me", headers=bearer(other)).status_code == 200  # l'autre appareil reste connecté


def test_changing_the_password_closes_every_open_session(make_user, mails):
    uid = make_user(email=MAIL)
    stolen = token_for(uid)
    client.post("/api/auth/forgot-password", json={"email": MAIL})
    r = client.post("/api/auth/reset-password", json={"email": MAIL, "code": mails[MAIL], "password": "NouveauSecret42"})
    assert r.status_code == 200
    r = client.get("/api/auth/me", headers=bearer(stolen))
    assert r.status_code == 401 and "Mot de passe changé" in r.json()["detail"]


def test_a_token_without_password_fingerprint_is_refused(make_user):
    uid = make_user()
    s = get_settings()
    legacy = jwt.encode({"sub": str(uid), "type": "access", "exp": 9999999999}, s.secret_key, algorithm=s.jwt_algorithm)
    assert client.get("/api/auth/me", headers=bearer(legacy)).status_code == 401


def test_the_telegraph_refuses_a_closed_token(make_user):
    editor = make_user("editor")
    token = token_for(editor)
    client.post("/api/auth/logout", headers=bearer(token))
    with client.websocket_connect("/ws/telegraphe") as ws:
        ws.send_json({"type": "auth", "token": token})
        try:
            ws.receive_json()
            raise AssertionError("connexion acceptée avec un jeton fermé")
        except WebSocketDisconnect as exc:
            assert exc.code == 4401


def test_verify_issues_a_token_bound_to_the_password(mails, db):
    register()
    token = verify(mails[MAIL]).json()["token"]
    payload = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    assert payload["jti"] and payload["pwd"]
    user = db.query(User).filter_by(email=MAIL).one()
    assert payload["pwd"] == jwt.decode(create_access_token(user), get_settings().secret_key,
                                        algorithms=["HS256"])["pwd"]


# ---------------------------------------------------------------- n°12 journal
def test_the_contact_name_cannot_impersonate_anyone(monkeypatch):
    monkeypatch.setattr(get_settings(), "contact_to", "comptoir@zone-franche.org")
    monkeypatch.setattr(mailer, "send_contact", lambda *a: None)
    body = {"name": "Moniteur\nALERTE ROUGE : évacuez", "mail": "x@zone-franche.org",
            "subj": "Ravitaillement", "msg": "Message de test assez long."}
    assert client.post("/api/contact", json=body).status_code == 202
    entry = client.get("/api/logs").json()[0]
    assert entry["actor_label"] == "Bureau de poste" and entry["kind"] == "info"
    assert "\n" not in entry["message"] and "(nom non vérifié)" in entry["message"]


# ---------------------------------------------------------------- n°16 air
def test_air_actions_are_limited_per_account(make_user):
    h = bearer(token_for(make_user()))
    codes = [client.post(f"/api/air/{'spike' if i % 2 else 'vent'}", headers=h).status_code for i in range(8)]
    assert codes[:6] == [200] * 6 and codes[6:] == [429, 429]


def test_the_air_stream_refuses_extra_viewers(monkeypatch):
    monkeypatch.setattr(air, "MAX_CLIENTS", 0)
    with client.websocket_connect("/ws/air") as ws:
        try:
            ws.receive_json()
            raise AssertionError("écran accepté au-delà de la limite")
        except WebSocketDisconnect as exc:
            assert exc.code == 1013


def test_a_refused_resignup_changes_nothing(mails, db):
    """Délai de 30 s pas écoulé : 429, et l'inscription en attente garde son nom et son mot de passe."""
    register()
    assert register(name="Squatteur", password="MotDePasseDuSquatteur1").status_code == 429
    db.expire_all()
    assert db.query(User).filter_by(email=MAIL).one().display_name == "Nina Vapeur"
