import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.main import app

# Routes de test qui déclenchent chaque type d'erreur
@app.get("/_t/{code}")
def _raise(code: int):
    raise HTTPException(status_code=code, detail=f"test {code}")

@app.get("/_boom")
def _boom():
    raise RuntimeError("secret interne")

class Item(BaseModel):
    qty: int

@app.post("/_valid")
def _valid(item: Item):
    return item


client = TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_http_errors_are_json(code):
    r = client.get(f"/_t/{code}")
    assert r.status_code == code
    assert r.json() == {"status": code, "detail": f"test {code}"}


def test_unknown_route_is_404_json():
    r = client.get("/nimporte-quoi")
    assert r.status_code == 404 and r.json()["status"] == 404


def test_validation_is_422_json():
    r = client.post("/_valid", json={"qty": "abc"})
    assert r.status_code == 422 and r.json()["status"] == 422


def test_500_hides_internal_cause():
    r = client.get("/_boom")
    assert r.status_code == 500
    assert r.json() == {"status": 500, "detail": "Erreur interne du serveur."}
    assert "secret" not in r.text


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "up"}


def test_cors_allows_front_origin():
    r = client.options("/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
