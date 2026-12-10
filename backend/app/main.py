"""API Cendres & Vapeur : fusion des deux backends de l'équipe.

- Socle (Ilija) : SQLAlchemy 2, configuration pydantic-settings, erreurs {status, detail}, RBAC relu en base,
  codes 2FA hachés en base, panier serveur, factures HTML + PDF, migrations Alembic, tests pytest.
- Fonctionnalités et contrat du front (mamad) : récupération de compte, gestion des rôles, bourse du cuivre,
  télégraphe et moniteur d'air en WebSocket, bureau de poste, journal des survivants, planning.
- Planning (branche planning) : écriture des éphémérides et des notes de quart.
"""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.access_log import access_log_middleware
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.headers import security_headers_middleware
from app.core.ratelimit import api_rate_limit_middleware
from app.db.session import SessionLocal
from app.routers import air, auth, barters, cart, colony, health, orders, products, promos, telegraph, users
from app.services import accounts

logger = logging.getLogger("cendres")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.admin_email and settings.admin_password:
        try:
            with SessionLocal() as db:
                accounts.ensure_admin(db)
        except Exception:
            logger.exception("Provisionnement de l'administrateur impossible (base injoignable ?)")
    if settings.mail_mode == "console":
        print("\n>>> MODE TEST : SMTP non configure. Les codes 2FA s'afficheront ICI.\n", flush=True)
    monitor = asyncio.create_task(air.monitor.run())  # mesures du soufre, diffusées sur /ws/air
    yield
    monitor.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await monitor


# Documentation interactive fermée par défaut (DOCS_ENABLED=true dans backend/.env pour la rouvrir)
docs = {} if settings.docs_enabled else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="Cendres & Vapeur — API", version="0.4.0", lifespan=lifespan, **docs)

app.middleware("http")(access_log_middleware)
app.middleware("http")(security_headers_middleware)
# Enregistré après les autres, donc exécuté en premier : une requête refusée n'est ni traitée ni journalisée
app.middleware("http")(api_rate_limit_middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)
for module in (health, auth, users, products, cart, promos, orders, barters, telegraph, air, colony):
    app.include_router(module.router)
