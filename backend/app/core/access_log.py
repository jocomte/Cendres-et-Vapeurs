"""Journal d'accès technique (#6) : une ligne `access_logs` par requête /api
(qui, depuis quelle IP, quelle route, quel code de réponse).

- L'utilisateur est lu dans le jeton SANS requête en base (un jeton invalide → anonyme).
- L'écriture se fait dans sa propre session, après la réponse : elle ne peut ni ralentir
  ni faire échouer la requête elle-même.
- La chaîne de requête n'est pas enregistrée : elle peut contenir un jeton (?token=…)."""
import logging

import jwt
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from app.core.config import get_settings
from app.core.ratelimit import client_ip
from app.db import session as db_session
from app.models import AccessLog

logger = logging.getLogger("cendres")
SKIPPED_PATHS = {"/api/health"}
# Lectures que le front répète toutes les 4 s : une ligne chacune remplirait la table sans rien apprendre
SKIPPED_READS = {"/api/logs", "/api/products"}


def _user_id(request: Request) -> int | None:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    s = get_settings()
    try:
        payload = jwt.decode(auth[7:].strip(), s.secret_key, algorithms=[s.jwt_algorithm])
        return int(payload["sub"]) if payload.get("type") == "access" else None
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        return None


def _write(user_id: int | None, ip: str | None, method: str, path: str, status: int) -> None:
    try:
        with db_session.SessionLocal() as db:
            db.add(AccessLog(user_id=user_id, ip_address=ip, method=method[:10], path=path[:500],
                             status_code=status))
            db.commit()
    except Exception as exc:  # noqa: BLE001 — base injoignable, utilisateur supprimé…
        logger.debug("[access_log] ligne non enregistrée : %s", exc)


async def access_log_middleware(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    skipped = path in SKIPPED_PATHS or (request.method == "GET" and path in SKIPPED_READS)
    if get_settings().access_log_enabled and path.startswith("/api") and not skipped:
        ip = client_ip(request)  # IP réelle, même derrière le proxy de Vite
        await run_in_threadpool(_write, _user_id(request), ip, request.method, path, response.status_code)
    return response
