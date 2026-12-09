"""Authentification en deux étapes, même contrat que server/main.py de mamad
(le front React l'appelle via src/services/authService.js) :

  POST /api/auth/register    → crée le compte puis envoie un code 2FA par e-mail      (202)
  POST /api/auth/login       → vérifie le mot de passe puis envoie un code 2FA          (202)
  POST /api/auth/resend      → renvoie un code (1 envoi max toutes les 30 s)           (202)
  POST /api/auth/verify-2fa  → vérifie le code et renvoie { token, role, name }
  GET  /api/auth/me          → profil du citoyen connecté (jeton requis)

Repris du serveur de mamad (récupération de compte) :
  POST /api/auth/login-code       → connexion sans mot de passe : code envoyé, puis /verify-2fa (202)
  POST /api/auth/forgot-password  → envoie un code de réinitialisation                          (202)
  POST /api/auth/reset-password   → {email, code, password} : nouveau mot de passe
Ces deux envois répondent pareil que l'adresse existe ou non (on ne révèle pas les comptes).
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_role
from app.core.errors import FIELD_MESSAGES
from app.core.passwords import hash_password, password_problem, verify_password
from app.core.roles import Role, role_code
from app.core.security import create_access_token
from app.db.session import get_db
from app.models import User
from app.services import accounts, journal, mailer, otp

router = APIRouter(prefix="/api/auth", tags=["auth"])

BAD_CREDENTIALS = "adresse ou mot de passe incorrect."
BAD_CODE = "code invalide ou expiré."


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


class ResetIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    password: str = Field(min_length=1)


# ---------- Outils ----------
def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _active_user(db: Session, email: str) -> User | None:
    user = accounts.find_by_email(db, email)
    return user if user is not None and user.is_active else None


def _sent() -> dict:
    s = get_settings()
    return {"sent": True, "expires_in": s.otp_ttl_seconds, "mode": s.mail_mode}


def _send_code(db: Session, user: User, request: Request, purpose: str = "login") -> dict:
    wait = otp.seconds_before_resend(db, user)
    if wait:
        raise HTTPException(429, f"un télégramme vient de partir, réessayez dans {wait} s.")
    code, challenge = otp.new_code(db, user, _client_ip(request), purpose)
    try:
        mailer.send_otp(user.email, code)
    except mailer.MailError as exc:
        db.delete(challenge)  # e-mail non parti : pas de délai d'attente pour réessayer
        db.commit()
        raise HTTPException(502, f"échec de l'envoi du télégramme : {exc}") from exc
    return _sent()


def _check_code(db: Session, user: User | None, code: str, purpose: str) -> None:
    if user is None:
        raise HTTPException(401, BAD_CODE)
    result = otp.check(db, user, code, purpose)
    if result == "too_many":
        raise HTTPException(429, "trop d'essais, demandez un nouveau code.")
    if result != "ok":
        raise HTTPException(401, BAD_CODE)


# ---------- Routes ----------
@router.post("/register", status_code=202)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    s = get_settings()
    email = accounts.normalize_email(body.email)
    if s.admin_email and email == accounts.normalize_email(s.admin_email):
        raise HTTPException(409, "cette adresse est réservée au compte administrateur.")
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    name = body.name.strip()
    if len(name) < 2:
        raise HTTPException(422, FIELD_MESSAGES["name"])
    if accounts.find_by_email(db, email) is not None:
        raise HTTPException(409, "un citoyen est déjà inscrit avec cette adresse.")
    try:
        user = accounts.create_user(db, name, email, body.password)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "un citoyen est déjà inscrit avec cette adresse.") from None
    try:
        return _send_code(db, user, request)
    except HTTPException:
        db.delete(user)  # e-mail non parti → on annule l'inscription pour pouvoir réessayer
        db.commit()
        raise


@router.post("/login", status_code=202)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = _active_user(db, body.email)
    # Même message dans les deux cas : on ne révèle pas si l'adresse existe
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, BAD_CREDENTIALS)
    return _send_code(db, user, request)


@router.post("/resend", status_code=202)
def resend(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    user = _active_user(db, body.email)
    if user is None or not otp.has_pending(db, user):
        raise HTTPException(404, "aucune connexion en cours, recommencez l'étape 1.")
    return _send_code(db, user, request)


@router.post("/verify-2fa")
def verify(body: VerifyIn, db: Session = Depends(get_db)):
    user = _active_user(db, body.email)
    _check_code(db, user, body.code, "login")

    user.last_login_at = otp.utcnow()
    db.commit()
    journal.log(user.display_name, "a prouvé sa citoyenneté (2FA validée).", "ok", user.id)
    role = role_code(user)
    token = create_access_token(user.id, extra={"name": user.display_name, "role": role})
    return {"token": token, "role": role, "name": user.display_name}


@router.get("/me")
def me(user: User = Depends(require_role(Role.USER))):
    return {"id": user.id, "name": user.display_name, "email": user.email, "role": role_code(user)}


# ---------- Récupération de compte (serveur de mamad) ----------
def _code_for_account(db: Session, email: str, request: Request, purpose: str) -> dict:
    """Envoie un code si le compte existe ; réponse identique sinon."""
    user = _active_user(db, email)
    if user is None:
        return _sent()
    return _send_code(db, user, request, purpose)


@router.post("/login-code", status_code=202)
def login_code(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    """Connexion sans mot de passe : le code reçu se valide ensuite sur /verify-2fa."""
    return _code_for_account(db, body.email, request, "login")


@router.post("/forgot-password", status_code=202)
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    """Étape 1 du changement de mot de passe : envoi d'un code de réinitialisation."""
    return _code_for_account(db, body.email, request, "reset")


@router.post("/reset-password")
def reset_password(body: ResetIn, db: Session = Depends(get_db)):
    """Étape 2 : code de réinitialisation + nouveau mot de passe."""
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    user = _active_user(db, body.email)
    _check_code(db, user, body.code, "reset")
    user.password_hash = hash_password(body.password)
    db.commit()
    journal.log(user.display_name, "a changé son mot de passe.", "info", user.id)
    return {"ok": True}
