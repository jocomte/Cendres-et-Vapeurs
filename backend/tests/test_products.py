"""Vitrine et votes : critères d'acceptation de l'issue #10."""
import pytest
from fastapi.testclient import TestClient

import app.models as m
from app.core.security import create_access_token
from app.main import app

client = TestClient(app)


def hdr(uid):
    return {"Authorization": f"Bearer {create_access_token(uid)}"}


@pytest.fixture
def product(db):
    def _p(name, active=True):
        p = m.Product(name=name, category="Survie", base_price=10, price=10, previous_price=10,
                      stock=5, is_active=active)
        db.add(p); db.commit()
        return p.id
    return _p


def names(headers=None):
    return [p["name"] for p in client.get("/api/products", headers=headers).json()]


def test_likes_reorder_catalog(make_user, product):
    a, b = product("A"), product("B")
    u1, u2 = make_user(email="u1@zone-franche.org"), make_user(email="u2@zone-franche.org")
    assert names() == ["A", "B"]
    client.post(f"/api/products/{b}/like", headers=hdr(u1))
    assert names() == ["B", "A"]
    client.post(f"/api/products/{a}/like", headers=hdr(u1))
    client.post(f"/api/products/{a}/like", headers=hdr(u2))
    assert names() == ["A", "B"]
    client.delete(f"/api/products/{a}/like", headers=hdr(u1))
    client.delete(f"/api/products/{a}/like", headers=hdr(u2))
    assert names() == ["B", "A"]


def test_like_is_unique_and_removable(make_user, product, db):
    uid, pid = make_user(), product("A")
    for _ in range(2):
        r = client.post(f"/api/products/{pid}/like", headers=hdr(uid))
        assert r.status_code == 200 and r.json()["likes"] == 1 and r.json()["liked"] is True
    assert db.query(m.ProductLike).count() == 1
    for _ in range(2):
        r = client.delete(f"/api/products/{pid}/like", headers=hdr(uid))
        assert r.status_code == 200 and r.json()["likes"] == 0 and r.json()["liked"] is False


def test_liked_is_personal(make_user, product):
    uid, pid = make_user(), product("A")
    client.post(f"/api/products/{pid}/like", headers=hdr(uid))
    assert client.get(f"/api/products/{pid}", headers=hdr(uid)).json()["liked"] is True
    guest = client.get(f"/api/products/{pid}").json()
    assert guest["likes"] == 1 and guest["liked"] is False


def test_guest_reads_but_cannot_vote(make_user, product):
    pid = product("A")
    assert names() == ["A"]
    assert client.post(f"/api/products/{pid}/like").status_code == 401
    assert client.post(f"/api/products/{pid}/like", headers=hdr(make_user("invite"))).status_code == 403


def test_unknown_or_inactive_product(make_user, product):
    uid, hidden = make_user(), product("Retiré", active=False)
    assert names() == []
    for pid in (hidden, 999):
        assert client.get(f"/api/products/{pid}").status_code == 404
        assert client.post(f"/api/products/{pid}/like", headers=hdr(uid)).status_code == 404
