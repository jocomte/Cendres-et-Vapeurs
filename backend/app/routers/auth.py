"""Authentification en deux étapes, même contrat que server/main.py de mamad
(le front React l'appelle via src/services/authService.js) :

  POST /api/auth/register    → crée le compte EN ATTENTE puis envoie un code par e-mail (202)
  POST /api/auth/login       → vérifie le mot de passe puis envoie un code 2FA          (202)
  POST /api/auth/resend      → renvoie un code (1 envoi max toutes les 30 s)           (202)
  POST /api/auth/verify-2fa  → vérifie le code et renvoie { token, role, name }
                               (pour une inscription : le code prouve l'adresse et active le compte)
  GET  /api/auth/me          → profil du citoyen connecté (jeton requis)
  POST /api/auth/logout      → ferme la session côté serveur : le jeton est refusé ensuite

Inscription : le compte reste inactif (is_active = FALSE) tant que le code reçu par e-mail n'est pas
validé. Inscrire l'adresse de quelqu'un d'autre ne la bloque donc plus : une nouvelle inscription sur une
adresse jamais confirmée reprend le compte en attente. Et /register répond pareil que l'adresse ait déjà
un compte ou non (aucun code ne part alors) : on ne révèle plus quelles adresses sont inscrites.

Repris du serveur de mamad (récupération de compte) :
  POST /api/auth/login-code       → connexion sans mot de passe : code envoyé, puis /verify-2fa (202)
  POST /api/auth/forgot-password  → envoie un code de réinitialisation                          (202)
  POST /api/auth/reset-password   → {email, code, password} : nouveau mot de passe
Ces deux envois répondent pareil que l'adresse existe ou non (on ne révèle pas les comptes).

Ne rien révéler, c'est aussi ne rien laisser deviner au temps de réponse ni aux refus :
- les limites par adresse (30 s entre deux télégrammes, 6 par heure) comptent toute adresse demandée,
  inscrite ou non ;
- les télégrammes de /register, /resend, /login-code et /forgot-password partent APRÈS la réponse :
  l'envoi SMTP (lent) ne trahit plus l'existence du compte ;
- /login vérifie un mot de passe factice quand l'adresse est inconnue : même temps de calcul.

Limitation des essais (app/core/ratelimit.py) : mots de passe et codes par compte et par IP,
e-mails par adresse, par IP et au total (quota Gmail). Au-delà : 429 avec l'en-tête Retry-After.
"""
import logging
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import bearer_scheme, require_role
from app.core.errors import FIELD_MESSAGES
from app.core import ratelimit as rl
from app.core.passwords import hash_password, password_problem, verify_password
from app.core.roles import Role, role_code
from app.core.security import create_access_token, decode_token, revoke
from app.db import session as db_session
from app.db.session import get_db
from app.models import User
from app.services import accounts, journal, mailer, otp

router = APIRouter(prefix="/api/auth", tags=["auth"])

BAD_CREDENTIALS = "adresse ou mot de passe incorrect."
BAD_CODE = "code invalide ou expiré."
logger = logging.getLogger("cendres")
# Hash d'un mot de passe que personne ne connaît : /login le vérifie quand l'adresse est inconnue,
# pour répondre dans le même temps que pour un vrai compte (sinon le chronomètre révèle les inscrits).
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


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
def _client_ip(request: Request) -> str:
    return rl.client_ip(request)


def _active_user(db: Session, email: str) -> User | None:
    user = accounts.find_by_email(db, email)
    return user if user is not None and user.is_active else None


def _sent() -> dict:
    s = get_settings()
    return {"sent": True, "expires_in": s.otp_ttl_seconds, "mode": s.mail_mode}


def _address_gate(email: str) -> None:
    """Limites par adresse, appliquées AVANT de savoir si le compte existe : la réponse (202 ou 429) est
    la même pour une adresse inscrite ou non. Une même boîte ne reçoit pas plus d'un télégramme toutes
    les 30 s ni plus de 6 par heure, et le site pas plus de 300 par jour (quota Gmail de toute la 2FA)."""
    key = accounts.normalize_email(email)
    rl.ensure_allowed(rl.MAIL_GLOBAL, "*", "le télégraphe est saturé")
    rl.ensure_allowed(rl.MAIL_EMAIL, key, "trop de télégrammes envoyés à cette adresse")
    cooldown = rl.mail_cooldown()
    if cooldown.window > 0:
        rl.enforce(cooldown, key, "un télégramme vient de partir")
    rl.limiter.add(rl.MAIL_EMAIL, key)


def _code_later(user_id: int, purpose: str, ip: str | None) -> None:
    """Après la réponse : crée le code puis l'envoie. Rien de tout cela ne retarde la réponse, qui ne
    trahit donc pas l'existence du compte. Si l'e-mail ne part pas, le code est retiré."""
    with db_session.SessionLocal() as db:
        user = db.get(User, user_id)
        if user is None:
            return
        code, challenge = otp.new_code(db, user, ip, purpose)
        try:
            mailer.send_otp(user.email, code)
        except mailer.MailError as exc:
            logger.warning("Télégramme non parti vers %s : %s", user.email, exc)
            db.delete(challenge)
            db.commit()


def _send_code(db: Session, user: User, request: Request, purpose: str = "login",
               tasks: BackgroundTasks | None = None) -> dict:
    """Crée le code et l'envoie. Avec `tasks`, tout se fait après la réponse (routes qui ne doivent pas
    révéler si le compte existe) ; sans, l'e-mail part tout de suite et un échec SMTP renvoie une 502."""
    rl.limiter.add(rl.MAIL_GLOBAL, "*")
    if tasks is not None:
        tasks.add_task(_code_later, user.id, purpose, _client_ip(request))
        return _sent()
    code, challenge = otp.new_code(db, user, _client_ip(request), purpose)
    try:
        mailer.send_otp(user.email, code)
    except mailer.MailError as exc:
        db.delete(challenge)  # e-mail non parti : pas de délai d'attente pour réessayer
        db.commit()
        raise HTTPException(502, f"échec de l'envoi du télégramme : {exc}") from exc
    return _sent()


def _check_code(db: Session, user: User | None, email: str, code: str, purpose: str) -> None:
    # Le plafond de 5 essais par code ne suffit pas : on peut redemander un code toutes les 30 s.
    # On compte donc aussi les échecs par compte, tous codes confondus.
    key = accounts.normalize_email(email)
    rl.ensure_allowed(rl.VERIFY_FAIL_EMAIL, key, "trop de codes erronés pour ce compte")
    result = otp.check(db, user, code, purpose) if user is not None else "bad"
    if result == "ok":
        # Boîte prouvée : plus besoin d'attendre 30 s pour l'étape suivante (ex. connexion juste après
        # un changement de mot de passe). Ne révèle rien : il fallait le code reçu par e-mail.
        rl.limiter.clear(rl.mail_cooldown(), key)
        return
    rl.limiter.add(rl.VERIFY_FAIL_EMAIL, key)
    if result == "too_many":
        raise HTTPException(429, "trop d'essais, demandez un nouveau code.")
    raise HTTPException(401, BAD_CODE)


def _mail_request(request: Request) -> None:
    """Toute demande d'e-mail compte pour l'IP, même vers une adresse inconnue (aucun e-mail ne part alors)."""
    rl.enforce(rl.MAIL_REQUEST_IP, _client_ip(request), "trop de demandes de télégramme")


# ---------- Routes ----------
@router.post("/register", status_code=202)
def register(body: RegisterIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    s = get_settings()
    email = accounts.normalize_email(body.email)
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    name = body.name.strip()
    if len(name) < 2:
        raise HTTPException(422, FIELD_MESSAGES["name"])
    reserved_name = accounts.name_problem(name)
    if reserved_name:
        raise HTTPException(422, reserved_name)
    # Comptés seulement pour une inscription valable : une faute de frappe ne bloque personne
    rl.enforce(rl.REGISTER_IP, _client_ip(request), "trop d'inscriptions depuis cette adresse")
    _mail_request(request)
    _address_gate(email)  # délai et quota refusés ici, avant toute modification
    # Haché dès maintenant, quelle que soit l'adresse ; tout le reste (lecture, écriture, e-mail) se fait
    # après la réponse : ni son contenu ni sa durée ne disent si l'adresse avait déjà un compte.
    tasks.add_task(_register_later, name, email, hash_password(body.password), _client_ip(request))
    return _sent()


def _register_later(name: str, email: str, password_hash: str, ip: str | None) -> None:
    s = get_settings()
    with db_session.SessionLocal() as db:
        existing = accounts.find_by_email(db, email)
        reserved = bool(s.admin_email) and email == accounts.normalize_email(s.admin_email)
        if reserved or (existing is not None and existing.is_active):
            return  # adresse déjà inscrite : aucun code (le titulaire se connecte ou utilise « mot de passe oublié »)
        if existing is not None:
            # Inscription jamais confirmée (peut-être faite par un autre) : celui qui prouvera l'adresse la reprend.
            existing.display_name, existing.password_hash = name, password_hash
            db.commit()
            user_id = existing.id
        else:
            try:
                user_id = accounts.create_user(db, name, email, password_hash=password_hash, active=False).id
            except IntegrityError:  # inscription simultanée sur la même adresse : l'autre requête s'en charge
                return
    rl.limiter.add(rl.MAIL_GLOBAL, "*")
    # Si l'e-mail ne part pas, le compte reste en attente : une nouvelle inscription le reprend.
    _code_later(user_id, "register", ip)


@router.post("/login", status_code=202)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    key = accounts.normalize_email(body.email)
    rl.enforce(rl.LOGIN_IP, _client_ip(request))
    # 5 mauvais mots de passe → compte bloqué 15 min, même pour le bon mot de passe (sinon le blocage ne sert à rien).
    # Le blocage vaut aussi pour une adresse inconnue : la réponse ne révèle pas si le compte existe.
    rl.ensure_allowed(rl.LOGIN_FAIL_EMAIL, key, "trop de mots de passe erronés pour ce compte")
    user = _active_user(db, body.email)
    # Même message ET même temps de calcul dans les deux cas : on ne révèle pas si l'adresse existe
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        rl.limiter.add(rl.LOGIN_FAIL_EMAIL, key)
        raise HTTPException(401, BAD_CREDENTIALS)
    _address_gate(user.email)
    return _send_code(db, user, request)


@router.post("/resend", status_code=202)
def resend(body: EmailIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Même réponse qu'il y ait ou non une demande en cours pour cette adresse."""
    _mail_request(request)
    _address_gate(body.email)
    user = accounts.find_by_email(db, body.email)
    if user is None or not otp.has_pending(db, user):
        return _sent()
    return _send_code(db, user, request, "login" if user.is_active else "register", tasks)


@router.post("/verify-2fa")
def verify(body: VerifyIn, request: Request, db: Session = Depends(get_db)):
    rl.enforce(rl.VERIFY_IP, _client_ip(request), "trop de codes essayés")
    user = accounts.find_by_email(db, body.email)
    new_account = user is not None and not user.is_active  # inscription en attente de preuve de l'adresse
    _check_code(db, user, body.email, body.code, "register" if new_account else "login")

    user.is_active = True
    user.last_login_at = otp.utcnow()
    db.commit()
    if new_account:
        journal.log(user.display_name, "a rejoint la colonie (adresse prouvée).", "ok", user.id)
    else:
        journal.log(user.display_name, "a prouvé sa citoyenneté (2FA validée).", "ok", user.id)
    role = role_code(user)
    token = create_access_token(user, extra={"name": user.display_name, "role": role})
    return {"token": token, "role": role, "name": user.display_name}


@router.get("/me")
def me(user: User = Depends(require_role(Role.USER))):
    return {"id": user.id, "name": user.display_name, "email": user.email, "role": role_code(user)}


@router.post("/logout")
def logout(_: User = Depends(require_role(Role.USER)),
           creds: HTTPAuthorizationCredentials = Depends(bearer_scheme)):
    """Déconnexion côté serveur : ce jeton est refusé jusqu'à son expiration, même s'il a été copié."""
    revoke(decode_token(creds.credentials))
    return {"ok": True}


# ---------- Récupération de compte (serveur de mamad) ----------
def _code_for_account(db: Session, email: str, request: Request, purpose: str, tasks: BackgroundTasks) -> dict:
    """Envoie un code si le compte existe ; réponse identique sinon (contenu, délai et limites)."""
    _mail_request(request)
    _address_gate(email)
    user = _active_user(db, email)
    if user is None:
        return _sent()
    return _send_code(db, user, request, purpose, tasks)


@router.post("/login-code", status_code=202)
def login_code(body: EmailIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Connexion sans mot de passe : le code reçu se valide ensuite sur /verify-2fa."""
    return _code_for_account(db, body.email, request, "login", tasks)


@router.post("/forgot-password", status_code=202)
def forgot_password(body: EmailIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Étape 1 du changement de mot de passe : envoi d'un code de réinitialisation."""
    return _code_for_account(db, body.email, request, "reset", tasks)


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    """Étape 2 : code de réinitialisation + nouveau mot de passe."""
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    rl.enforce(rl.VERIFY_IP, _client_ip(request), "trop de codes essayés")
    user = _active_user(db, body.email)
    _check_code(db, user, body.email, body.code, "reset")
    user.password_hash = hash_password(body.password)  # nouvelle empreinte : tous les anciens jetons tombent
    db.commit()
    journal.log(user.display_name, "a changé son mot de passe (sessions ouvertes fermées).", "info", user.id)
    return {"ok": True}
