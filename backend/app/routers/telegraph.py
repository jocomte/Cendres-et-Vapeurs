"""Le télégraphe de l'ombre (#13) : chat instantané réservé aux Éditeurs et Administrateurs.
Repris du serveur de mamad, en SQLAlchemy.

  GET /api/telegraphe/messages        → les 100 derniers messages, du plus ancien au plus récent (Éditeur+)
  WS  /ws/telegraphe                  → 1er message {"type": "auth", "token": "<JWT>"} (sous 10 s),
                                         puis envoi {"content": "..."} ; chaque message est diffusé à tous

- le jeton ne passe PAS dans l'URL : une URL finit dans les journaux du serveur et des proxys et dans
  l'historique du navigateur ; un message WebSocket, non ;
- le rôle est vérifié À LA CONNEXION et À CHAQUE ENVOI (relu en base) ; refus → fermeture
  avec le code 4401 (jeton) ou 4403 (rôle) ;
- chaque message est enregistré en SQL (shadow_telegraph_messages) avant d'être diffusé ;
- l'auteur vient du jeton, jamais du message : impossible d'usurper un nom.
"""
import asyncio

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core import ratelimit as rl
from app.core.deps import require_role, user_from_token
from app.core.roles import Role, role_of
from app.db import session as db_session
from app.db.session import get_db
from app.models import RoleRecord, ShadowTelegraphMessage, User

router = APIRouter(tags=["telegraphe"])
MIN_ROLE = Role.EDITOR
MAX_LENGTH = 2000
AUTH_TIMEOUT = 10  # secondes pour envoyer le message d'authentification


def _rows(db: Session, *where, newest_first: bool = False, limit: int | None = None):
    order = (ShadowTelegraphMessage.created_at.desc(), ShadowTelegraphMessage.id.desc())
    query = (select(ShadowTelegraphMessage, User.display_name, RoleRecord.label)
             .outerjoin(User, User.id == ShadowTelegraphMessage.user_id)
             .outerjoin(RoleRecord, RoleRecord.id == User.role_id)
             .where(*where).order_by(*order))
    if limit:
        query = query.limit(limit)
    return db.execute(query).all()


def message_out(row) -> dict:
    message, name, role_label = row
    return {"id": message.id, "content": message.content,
            "created_at": message.created_at.isoformat() if message.created_at else None,
            "display_name": name or "Citoyen effacé", "role_label": role_label or ""}


@router.get("/api/telegraphe/messages")
def history(_: User = Depends(require_role(MIN_ROLE)), db: Session = Depends(get_db)):
    return [message_out(r) for r in reversed(_rows(db, limit=100))]


# ------------------------------------------------------------------ WebSocket
def _role_of_token(token: str) -> tuple[int | None, Role]:
    with db_session.SessionLocal() as db:
        user = user_from_token(db, token)
        return (user.id if user else None), role_of(user)


def _save(user_id: int, content: str) -> dict:
    with db_session.SessionLocal() as db:
        message = ShadowTelegraphMessage(user_id=user_id, content=content)
        db.add(message)
        db.commit()  # le trigger shadow_telegraph_min_role (MySQL) revérifie le rôle côté base
        return message_out(_rows(db, ShadowTelegraphMessage.id == message.id)[0])


class Hub:
    """Connexions ouvertes, pour diffuser chaque message à tous."""

    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def broadcast(self, data: dict) -> None:
        for client in list(self.clients):
            try:
                await client.send_json(data)
            except Exception:  # noqa: BLE001 — client parti
                self.clients.discard(client)


hub = Hub()


async def _read_token(ws: WebSocket) -> str:
    """Premier message attendu : {"type": "auth", "token": "..."}. Chaîne vide si absent, invalide ou trop tard."""
    try:
        data = await asyncio.wait_for(ws.receive_json(), AUTH_TIMEOUT)
    except (asyncio.TimeoutError, ValueError, KeyError):
        return ""
    if isinstance(data, dict) and data.get("type") == "auth" and isinstance(data.get("token"), str):
        return data["token"][:4096]
    return ""


@router.websocket("/ws/telegraphe")
async def telegraphe(ws: WebSocket):
    # On accepte PUIS on ferme avec un code précis : refuser avant d'accepter renverrait une simple
    # erreur HTTP 403 que le navigateur ne distingue pas d'une coupure réseau.
    await ws.accept()
    try:
        token = await _read_token(ws)
    except WebSocketDisconnect:
        return
    user_id, role = await run_in_threadpool(_role_of_token, token)  # accès base hors de la boucle async
    if user_id is None:
        await ws.close(code=4401)  # jeton absent, invalide ou expiré
        return
    if role < MIN_ROLE:
        await ws.close(code=4403)  # Invité / Utilisateur : refusé
        return

    hub.clients.add(ws)
    try:
        while True:
            data = await ws.receive_json()
            content = str(data.get("content", "") if isinstance(data, dict) else "").strip()[:MAX_LENGTH]
            if not content:
                continue
            wait = rl.limiter.hit(rl.TELEGRAPH_USER, str(user_id))
            if wait:  # anti-inondation : 30 messages par minute et par compte
                await ws.send_json({"type": "error", "detail": f"trop de messages, patientez {wait} s."})
                continue
            # Revérification à chaque envoi : un rôle retiré coupe l'accès immédiatement
            user_id, role = await run_in_threadpool(_role_of_token, token)
            if user_id is None or role < MIN_ROLE:
                await ws.send_json({"type": "error", "detail": "accréditation retirée."})
                await ws.close(code=4403)
                break
            try:
                message = await run_in_threadpool(_save, user_id, content)
            except Exception:  # noqa: BLE001 — base injoignable : on prévient l'auteur sans couper
                await ws.send_json({"type": "error", "detail": "message non enregistré, réessayez."})
                continue
            await hub.broadcast(message)
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(ws)
