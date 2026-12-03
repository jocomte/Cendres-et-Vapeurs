"""Gestionnaires d'erreurs globaux : toute erreur renvoie {"status": <code>, "detail": "..."}.
Le front React (src/services/api.js) lit `detail` comme une chaîne de caractères."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("cendres")

DATABASE_DOWN = "base de données injoignable : lancez `docker compose up -d` à la racine du projet."
# Codes MySQL « serveur injoignable / connexion perdue / accès refusé à la base ».
# PyMySQL range ces erreurs ET les refus de triggers (1644) ou de CHECK (3819) dans
# la même classe OperationalError : il faut donc trier par code.
DB_UNREACHABLE_ERRNOS = {1040, 1045, 1049, 2002, 2003, 2005, 2006, 2013}
MYSQL_SIGNAL_ERRNO = 1644  # SIGNAL SQLSTATE '45000' (procédure enforce_min_role)


def _mysql_errno(exc: DBAPIError) -> int | None:
    args = getattr(exc.orig, "args", ())
    return args[0] if args and isinstance(args[0], int) else None

DEFAULT_DETAILS = {
    400: "Requête invalide.",
    401: "Authentification requise.",
    403: "Accès interdit : droits insuffisants.",
    404: "Ressource introuvable.",
    405: "Méthode non autorisée.",
    500: "Erreur interne du serveur.",
}

# Messages lisibles pour les champs des formulaires du front (identiques au serveur de mamad)
FIELD_MESSAGES = {
    "email": "adresse invalide.",
    "password": "mot de passe requis.",
    "name": "nom requis (2 à 40 caractères).",
    "code": "code à 6 chiffres attendu.",
}


def error_response(status: int, detail, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"status": status, "detail": detail}, headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        detail = exc.detail or DEFAULT_DETAILS.get(exc.status_code, "Erreur.")
        return error_response(exc.status_code, detail, getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        # Champ connu d'un formulaire du front → message court et lisible
        if errors and errors[0]["loc"] and errors[0]["loc"][-1] in FIELD_MESSAGES:
            return error_response(422, FIELD_MESSAGES[errors[0]["loc"][-1]])
        # Sinon : on résume les champs fautifs
        msgs = [f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}" for e in errors]
        return error_response(422, "; ".join(msgs) or "Données invalides.")

    @app.exception_handler(DBAPIError)
    async def database_error_handler(request: Request, exc: DBAPIError):
        errno = _mysql_errno(exc)
        # Base éteinte ou injoignable : on le dit clairement plutôt qu'une 500 générique
        if exc.connection_invalidated or errno in DB_UNREACHABLE_ERRNOS:
            logger.error("Base de données injoignable sur %s %s : %s", request.method, request.url.path, exc.orig)
            return error_response(503, DATABASE_DOWN)
        # Refus d'un trigger (procédure enforce_min_role) : son message est fait pour l'utilisateur
        if errno == MYSQL_SIGNAL_ERRNO:
            return error_response(403, str(exc.orig.args[1]) if len(exc.orig.args) > 1 else DEFAULT_DETAILS[403])
        # Toute autre erreur SQL : cause loggée, jamais révélée au client
        logger.exception("Erreur SQL sur %s %s", request.method, request.url.path)
        return error_response(500, DEFAULT_DETAILS[500])

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        # On logge la vraie cause côté serveur, mais on ne la révèle JAMAIS au client
        logger.exception("Erreur non gérée sur %s %s", request.method, request.url.path)
        return error_response(500, DEFAULT_DETAILS[500])
