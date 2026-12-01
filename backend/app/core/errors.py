"""Gestionnaires d'erreurs globaux : toute erreur renvoie {"status": <code>, "detail": "..."}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("cendres")

DEFAULT_DETAILS = {
    400: "Requête invalide.",
    401: "Authentification requise.",
    403: "Accès interdit : droits insuffisants.",
    404: "Ressource introuvable.",
    405: "Méthode non autorisée.",
    500: "Erreur interne du serveur.",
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
        # 422 : on résume les champs fautifs de façon lisible
        msgs = [f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}" for e in exc.errors()]
        return error_response(422, "; ".join(msgs) or "Données invalides.")

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        # On logge la vraie cause côté serveur, mais on ne la révèle JAMAIS au client
        logger.exception("Erreur non gérée sur %s %s", request.method, request.url.path)
        return error_response(500, DEFAULT_DETAILS[500])
