import pymysql
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

from app.main import app

# Routes de test qui déclenchent chaque type d'erreur
@app.get("/_t/{code}")
def _raise(code: int):
    raise HTTPException(status_code=code, detail=f"test {code}")

@app.get("/_boom")
def _boom():
    raise RuntimeError("secret interne")

@app.get("/_db_down")
def _db_down():
    # Erreur réelle de PyMySQL quand MySQL est éteint
    raise OperationalError("SELECT 1", {}, pymysql.err.OperationalError(
        2003, "Can't connect to MySQL server (mot-de-passe-interne)"))

@app.get("/_db_trigger")
def _db_trigger():
    # Refus de la procédure enforce_min_role (SIGNAL SQLSTATE '45000')
    raise OperationalError("INSERT ...", {}, pymysql.err.OperationalError(
        1644, "Accès refusé : niveau 2 requis pour écrire dans shadow_telegraph_messages"))

@app.get("/_db_check")
def _db_check():
    # Violation d'une contrainte CHECK : même classe d'erreur, mais pas une panne
    raise OperationalError("INSERT ...", {}, pymysql.err.OperationalError(
        3819, "Check constraint 'products_chk_1' is violated."))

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


def test_validation_of_known_field_is_readable():
    r = client.post("/api/auth/login", json={"email": "pas-une-adresse", "password": "x"})
    assert r.status_code == 422 and r.json()["detail"] == "adresse invalide."


def test_500_hides_internal_cause():
    r = client.get("/_boom")
    assert r.status_code == 500
    assert r.json() == {"status": 500, "detail": "Erreur interne du serveur."}
    assert "secret" not in r.text


def test_database_down_is_503_without_internal_details():
    r = client.get("/_db_down")
    assert r.status_code == 503 and r.json()["status"] == 503
    assert "docker compose" in r.json()["detail"] and "mot-de-passe-interne" not in r.text


def test_trigger_refusal_is_403_with_its_message():
    r = client.get("/_db_trigger")
    assert r.status_code == 403
    assert r.json()["detail"] == "Accès refusé : niveau 2 requis pour écrire dans shadow_telegraph_messages"


def test_other_sql_error_is_500_not_database_down():
    r = client.get("/_db_check")
    assert r.status_code == 500 and r.json()["detail"] == "Erreur interne du serveur."
    assert "products_chk_1" not in r.text


@pytest.mark.parametrize("path", ["/health", "/api/health"])
def test_health(path):
    r = client.get(path)
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["database"] == "up"


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5174"])
def test_cors_allows_front_origin(origin):
    r = client.options("/health", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == origin


def test_cors_refuses_foreign_origin():
    r = client.options("/health", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") is None
