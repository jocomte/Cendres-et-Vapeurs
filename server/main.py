"""API d'authentification de Cendres & Vapeur (FastAPI).

Parcours :
  POST /api/auth/register     → crée le compte puis envoie un code 2FA par SMTP
  POST /api/auth/login        → vérifie le mot de passe puis envoie un code 2FA par SMTP
  POST /api/auth/resend       → renvoie un code (1 envoi max toutes les 30 s)
  POST /api/auth/verify-2fa   → vérifie le code et renvoie { token, role, name }

Lancement :  uvicorn main:app --reload --port 8000
Doc interactive (Swagger) : http://localhost:8000/docs
"""
import re
import time

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field

import otp
import users
import hmac

from config import (
    ADMIN_EMAIL,
    ADMIN_NAME,
    ADMIN_PASSWORD,
    FRONT_ORIGIN,
    JWT_MINUTES,
    JWT_SECRET,
    MAIL_MODE,
    MYSQL_HOST,
    OTP_TTL,
)
from mailer import MailError, send_otp

app = FastAPI(title="Cendres & Vapeur — API", version="0.3.0")

# Autorise le front React (Vite, port 5173) à appeler l'API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONT_ORIGIN],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",  # Vite peut prendre 5173, 5174…
    allow_methods=["*"],
    allow_headers=["*"],
)

MESSAGES = {
    "email": "adresse invalide.",
    "password": "mot de passe requis.",
    "name": "nom requis (2 à 40 caractères).",
    "code": "code à 6 chiffres attendu.",
}


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    """Erreurs de validation au format attendu par le front : { "detail": "texte" }."""
    errors = exc.errors()
    field_name = errors[0]["loc"][-1] if errors else "?"
    return JSONResponse(status_code=422, content={"detail": MESSAGES.get(field_name, "requête invalide.")})


# ---------- Schémas ----------
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    email: EmailStr
    password: str = Field(min_length=1)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class EmailIn(BaseModel):
    email: EmailStr


class VerifyIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


def is_admin(email: str, password: str) -> bool:
    """Vrai seulement si l'e-mail ET le mot de passe sont ceux du compte admin défini dans server/.env."""
    if not ADMIN_EMAIL or not ADMIN_PASSWORD:
        return False
    return email == ADMIN_EMAIL and hmac.compare_digest(password.encode(), ADMIN_PASSWORD.encode())


def password_problem(password: str) -> str | None:
    """Même règle que le front : 8 caractères min., au moins une lettre et un chiffre."""
    if len(password) < 8:
        return "mot de passe trop court (8 caractères minimum)."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "le mot de passe doit contenir au moins une lettre et un chiffre."
    return None


def send_code(email: str, role: str, purpose: str = "login") -> dict:
    wait = otp.seconds_before_resend(email)
    if wait:
        raise HTTPException(status_code=429, detail=f"un télégramme vient de partir, réessayez dans {wait} s.")
    code = otp.new_code(email, role, purpose)
    try:
        send_otp(email, code)
    except MailError as exc:
        raise HTTPException(status_code=502, detail=f"échec de l'envoi du télégramme : {exc}") from exc
    return {"sent": True, "expires_in": OTP_TTL, "mode": MAIL_MODE}


# ---------- Routes ----------
@app.get("/api/health")
def health():
    return {"status": "ok", "mail_mode": MAIL_MODE}


@app.on_event("startup")
def announce_mode():
    if MYSQL_HOST:
        migrated = users.migrate_json_users()
        if migrated:
            print(f">>> {migrated} compte(s) JSON importé(s) dans MySQL.", flush=True)
        users.ensure_admin(ADMIN_EMAIL, ADMIN_NAME, ADMIN_PASSWORD)
    if MAIL_MODE == "console":
        print("\n>>> MODE TEST : SMTP non configure. Les codes 2FA s'afficheront ICI.", flush=True)
        print(">>> Pour de vrais e-mails : remplir server/.env (voir .env.example) puis relancer.\n", flush=True)
    else:
        print("\n>>> Envoi des codes par SMTP actif.\n", flush=True)


@app.post("/api/auth/register", status_code=202)
def register(body: RegisterIn):
    email = body.email.lower()
    if ADMIN_EMAIL and email == ADMIN_EMAIL:
        raise HTTPException(status_code=409, detail="cette adresse est réservée au compte administrateur.")
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    name = body.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=422, detail=MESSAGES["name"])
    try:
        user = users.create(name, email, body.password)
    except ValueError:
        raise HTTPException(status_code=409, detail="un citoyen est déjà inscrit avec cette adresse.") from None
    try:
        return send_code(email, user["role"])
    except HTTPException:
        users.delete(email)  # e-mail non parti → on annule l'inscription pour pouvoir réessayer
        raise


@app.post("/api/auth/login", status_code=202)
def login(body: LoginIn):
    email = body.email.lower()
    # 1) Compte administrateur (défini dans server/.env)
    if not MYSQL_HOST and is_admin(email, body.password):
        return send_code(email, "admin")
    # 2) Comptes citoyens (JSON ou MySQL), avec leur rôle défini en base
    user = users.find(email)
    # Même message dans les deux cas : on ne révèle pas si l'adresse existe
    if not user or not users.check_password(user, body.password):
        raise HTTPException(status_code=401, detail="adresse ou mot de passe incorrect.")
    return send_code(email, user["role"])


@app.post("/api/auth/resend", status_code=202)
def resend(body: EmailIn):
    email = body.email.lower()
    challenge = otp.get(email)
    if not challenge:
        raise HTTPException(status_code=404, detail="aucune connexion en cours, recommencez l'étape 1.")
    return send_code(email, challenge.role, challenge.purpose)


@app.post("/api/auth/verify-2fa")
def verify(body: VerifyIn):
    email = body.email.lower()
    ok, reason, challenge = otp.check(email, body.code, "login")
    if not ok:
        if reason == "too_many":
            raise HTTPException(status_code=429, detail="trop d'essais, demandez un nouveau code.")
        raise HTTPException(status_code=401, detail="code invalide ou expiré.")

    user = users.find(email) or {}
    name = (
        ADMIN_NAME
        if challenge.role == "admin" and email == ADMIN_EMAIL
        else user.get("name", email.split("@")[0])
    )
    users.touch_login(email)
    now = int(time.time())
    token = jwt.encode(
        {"sub": email, "name": name, "role": challenge.role, "iat": now, "exp": now + JWT_MINUTES * 60},
        JWT_SECRET,
        algorithm="HS256",
    )
    return {"token": token, "role": challenge.role, "name": name}


# ---------- Mot de passe oublié ----------
class ResetIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    password: str = Field(min_length=1)


def code_for_account(email: str, purpose: str) -> dict:
    """Envoie un code si le compte existe. Réponse identique sinon :
    on ne révèle pas quelles adresses ont un compte."""
    if ADMIN_EMAIL and email == ADMIN_EMAIL:
        # L'admin est défini dans server/.env : connexion par mot de passe uniquement
        raise HTTPException(status_code=403, detail="le compte administrateur se connecte avec son mot de passe (défini dans server/.env).")
    user = users.find(email)
    if not user:
        return {"sent": True, "expires_in": OTP_TTL, "mode": MAIL_MODE}
    return send_code(email, user["role"], purpose)


@app.post("/api/auth/login-code", status_code=202)
def login_code(body: EmailIn):
    """Connexion sans mot de passe : un code est envoyé, puis vérifié par /verify-2fa."""
    return code_for_account(body.email.lower(), "login")


@app.post("/api/auth/forgot-password", status_code=202)
def forgot_password(body: EmailIn):
    """Étape 1 du changement de mot de passe : envoi d'un code de réinitialisation."""
    return code_for_account(body.email.lower(), "reset")


@app.post("/api/auth/reset-password")
def reset_password(body: ResetIn):
    """Étape 2 : code de réinitialisation + nouveau mot de passe."""
    email = body.email.lower()
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    ok, reason, _ = otp.check(email, body.code, "reset")
    if not ok:
        if reason == "too_many":
            raise HTTPException(status_code=429, detail="trop d'essais, demandez un nouveau code.")
        raise HTTPException(status_code=401, detail="code invalide ou expiré.")
    users.set_password(email, body.password)
    return {"ok": True}


# ---------- Gestion des rôles (dashboard) ----------
LEVELS = {"invite": 0, "user": 1, "editor": 2, "admin": 3}


def current_user(authorization: str = Header(default="")) -> dict:
    """Lit le jeton JWT envoyé par le front (Authorization: Bearer ...)
    puis relit le compte EN BASE : un rôle retiré prend effet tout de suite."""
    token = authorization.removeprefix("Bearer ").strip()
    try:
        data = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="session expirée, reconnectez-vous.") from None
    user = users.find(data.get("sub", ""))
    if not user:
        raise HTTPException(status_code=401, detail="compte introuvable ou désactivé.")
    return user


def require(level: int):
    """Dépendance FastAPI : refuse (403) si le rôle est trop bas."""
    def check(user: dict = Depends(current_user)) -> dict:
        if LEVELS.get(user["role"], 0) < level:
            raise HTTPException(status_code=403, detail="accréditation insuffisante.")
        return user
    return check


class RoleIn(BaseModel):
    role: str


@app.get("/api/users")
def list_users(_: dict = Depends(require(2))):
    """Liste des citoyens : éditeurs et administrateurs."""
    return users.list_all()


@app.patch("/api/users/{user_id}/role")
def change_role(user_id: str, body: RoleIn, me: dict = Depends(require(3))):
    """Changement de rôle : administrateurs uniquement."""
    if body.role not in LEVELS:
        raise HTTPException(status_code=422, detail="rôle inconnu.")
    target = users.find_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="citoyen introuvable.")
    if target["email"] == me["email"]:
        raise HTTPException(status_code=403, detail="vous ne pouvez pas modifier votre propre rôle.")
    if ADMIN_EMAIL and target["email"] == ADMIN_EMAIL:
        raise HTTPException(status_code=403, detail="le compte administrateur principal est défini dans server/.env.")
    users.set_role(user_id, body.role)
    return {"ok": True}

# Routes boutique : panier, promotions, commandes et factures, adossées au schéma MySQL officiel.
from shop_api import router as shop_router
app.include_router(shop_router)
