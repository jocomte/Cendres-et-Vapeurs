"""Le télégraphe de l'ombre (#13) : chat instantané réservé aux Éditeurs et Administrateurs.

  - WebSocket : WS /ws/telegraphe?token=<JWT>
  - le rôle est vérifié À LA CONNEXION et À CHAQUE ENVOI (relu en base) ;
    refus → la connexion est fermée avec le code 4401 (jeton) ou 4403 (rôle) ;
  - chaque message est enregistré en SQL (table shadow_telegraph_messages)
    puis diffusé à tous les clients connectés ;
  - l'auteur vient du jeton, jamais du message : impossible d'usurper un nom.
"""
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from database import db
from security import level_of, require, user_from_token

router = APIRouter()
MIN_LEVEL = 2  # Éditeur

MESSAGE_SELECT = """
    SELECT m.id, m.content, m.created_at, u.display_name, r.label AS role_label
    FROM shadow_telegraph_messages AS m
    LEFT JOIN users AS u ON u.id = m.user_id
    LEFT JOIN roles AS r ON r.id = u.role_id
"""


def _serialize(row: dict) -> dict:
    row["created_at"] = row["created_at"].isoformat()
    row["display_name"] = row["display_name"] or "Citoyen effacé"
    return row


@router.get("/api/telegraphe/messages")
def history(_: dict = Depends(require(MIN_LEVEL))):
    """Les 100 derniers messages, du plus ancien au plus récent."""
    with db() as (_connection, cursor):
        cursor.execute(MESSAGE_SELECT + " ORDER BY m.created_at DESC, m.id DESC LIMIT 100")
        rows = cursor.fetchall()
    return [_serialize(row) for row in reversed(rows)]


def _save_message(user_id: int, content: str) -> dict:
    with db() as (connection, cursor):
        # Le trigger shadow_telegraph_min_role revérifie le rôle côté base
        cursor.execute("INSERT INTO shadow_telegraph_messages (user_id, content) VALUES (%s, %s)", (user_id, content))
        connection.commit()
        cursor.execute(MESSAGE_SELECT + " WHERE m.id = %s", (cursor.lastrowid,))
        return _serialize(cursor.fetchone())


class Hub:
    """Garde la liste des connexions ouvertes pour diffuser les messages à tous."""

    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def broadcast(self, data: dict) -> None:
        for client in list(self.clients):
            try:
                await client.send_json(data)
            except Exception:
                self.clients.discard(client)


hub = Hub()


@router.websocket("/ws/telegraphe")
async def telegraphe(ws: WebSocket):
    token = ws.query_params.get("token", "")
    user = await run_in_threadpool(user_from_token, token)  # accès base hors de la boucle async
    # On accepte PUIS on ferme avec un code précis : refuser avant d'accepter renverrait
    # une simple erreur HTTP 403 que le navigateur ne sait pas distinguer d'une coupure réseau.
    await ws.accept()
    if not user:
        await ws.close(code=4401)  # jeton absent ou expiré
        return
    if level_of(user) < MIN_LEVEL:
        await ws.close(code=4403)  # Invité / Utilisateur : refusé
        return

    hub.clients.add(ws)
    try:
        while True:
            data = await ws.receive_json()
            content = str(data.get("content", "")).strip()[:2000]
            if not content:
                continue
            # Revérification à chaque envoi : un rôle retiré coupe l'accès immédiatement
            user = await run_in_threadpool(user_from_token, token)
            if level_of(user) < MIN_LEVEL:
                await ws.send_json({"type": "error", "detail": "accréditation retirée."})
                await ws.close(code=4403)
                break
            message = await run_in_threadpool(_save_message, user["id"], content)
            await hub.broadcast(message)
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(ws)
