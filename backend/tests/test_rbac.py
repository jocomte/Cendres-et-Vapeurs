from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.deps import require_role
from app.core.errors import register_error_handlers
from app.core.roles import Role, role_of
from app.core.security import create_access_token
from app.db.session import Base, enable_sqlite_fk, get_db
from app.models import User

# route de test -> rôle minimal exigé
ROUTES = [("public", Role.INVITE), ("user", Role.USER), ("editor", Role.EDITOR), ("admin", Role.ADMIN)]
LEVEL = {None: 0, "user": 1, "editor": 2, "admin": 3}


def make_handler(role):
    def handler(user=Depends(require_role(role))):
        return {"ok": True}
    return handler


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def future():
    return datetime.now(timezone.utc) + timedelta(minutes=30)


@pytest.fixture
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_sqlite_fk(engine)
    Base.metadata.create_all(engine)
    ids = {}
    with Session(engine) as s:
        for role in ("user", "editor", "admin"):
            u = User(name=role, email=f"{role}@x.org", password_hash="h", role=role)
            s.add(u)
            s.commit()
            ids[role] = u.id

    app = FastAPI()
    register_error_handlers(app)

    def override_db():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_db] = override_db
    for name, role in ROUTES:
        app.add_api_route(f"/{name}", make_handler(role), methods=["GET"])
    return SimpleNamespace(client=TestClient(app), engine=engine, ids=ids)


# ---------- la matrice complète : 4 profils x 4 routes ----------
@pytest.mark.parametrize("who", [None, "user", "editor", "admin"])
@pytest.mark.parametrize("route,need", [("public", 0), ("user", 1), ("editor", 2), ("admin", 3)])
def test_access_matrix(env, who, route, need):
    headers = {} if who is None else auth(create_access_token(env.ids[who]))
    r = env.client.get(f"/{route}", headers=headers)
    if LEVEL[who] >= need:
        assert r.status_code == 200
    elif who is None:
        assert r.status_code == 401
    else:
        assert r.status_code == 403


# ---------- format des erreurs ----------
def test_401_is_json_with_bearer_header(env):
    r = env.client.get("/user")
    assert r.status_code == 401
    assert r.json() == {"status": 401, "detail": "Authentification requise."}
    assert r.headers["www-authenticate"] == "Bearer"


def test_403_is_json(env):
    r = env.client.get("/admin", headers=auth(create_access_token(env.ids["editor"])))
    assert r.status_code == 403
    assert r.json() == {"status": 403, "detail": "Réservé aux administrateurs."}


# ---------- jetons invalides : toujours 401 ----------
def test_garbage_token(env):
    assert env.client.get("/user", headers=auth("pas.un.jeton")).status_code == 401


def test_expired_token(env):
    assert env.client.get("/user", headers=auth(create_access_token(env.ids["user"], minutes=-1))).status_code == 401


def test_token_signed_with_another_key(env):
    t = jwt.encode({"sub": str(env.ids["admin"]), "type": "access", "exp": future()},
                   "une-autre-cle-secrete-de-plus-de-32-octets!!", algorithm="HS256")
    assert env.client.get("/admin", headers=auth(t)).status_code == 401


def test_alg_none_token_refused(env):
    t = jwt.encode({"sub": str(env.ids["admin"]), "type": "access", "exp": future()}, None, algorithm="none")
    assert env.client.get("/admin", headers=auth(t)).status_code == 401


def test_wrong_token_type_refused(env):
    t = jwt.encode({"sub": str(env.ids["admin"]), "type": "refresh", "exp": future()},
                   get_settings().secret_key, algorithm="HS256")
    assert env.client.get("/admin", headers=auth(t)).status_code == 401


def test_non_bearer_scheme_counts_as_guest(env):
    assert env.client.get("/user", headers={"Authorization": "Basic abc"}).status_code == 401
    assert env.client.get("/public", headers={"Authorization": "Basic abc"}).status_code == 200


# ---------- le rôle vient de la base, pas du jeton ----------
def test_unknown_user_id_refused(env):
    assert env.client.get("/user", headers=auth(create_access_token(99999))).status_code == 401


def test_deactivated_user_refused(env):
    h = auth(create_access_token(env.ids["admin"]))
    assert env.client.get("/admin", headers=h).status_code == 200
    with Session(env.engine) as s:
        s.get(User, env.ids["admin"]).is_active = False
        s.commit()
    assert env.client.get("/admin", headers=h).status_code == 401


def test_demotion_applies_immediately(env):
    h = auth(create_access_token(env.ids["admin"]))
    assert env.client.get("/admin", headers=h).status_code == 200
    with Session(env.engine) as s:
        s.get(User, env.ids["admin"]).role = "user"
        s.commit()
    assert env.client.get("/admin", headers=h).status_code == 403


# ---------- unitaires ----------
def test_role_of_fails_closed():
    assert role_of(None) == Role.INVITE
    assert role_of(SimpleNamespace(role="hacker")) == Role.INVITE
    assert role_of(SimpleNamespace(role="admin")) == Role.ADMIN


def test_role_order():
    assert Role.INVITE < Role.USER < Role.EDITOR < Role.ADMIN
