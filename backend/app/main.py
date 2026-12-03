import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.db.session import SessionLocal
from app.routers import auth, health
from app.services import accounts

logger = logging.getLogger("cendres")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Provisionne l'admin du .env. Si la base est éteinte, l'API démarre quand même
    # (/health répondra 503) au lieu de planter au lancement.
    if settings.admin_email and settings.admin_password:
        try:
            with SessionLocal() as db:
                accounts.ensure_admin(db)
        except Exception:
            logger.exception("Provisionnement de l'administrateur impossible (base injoignable ?)")
    if settings.mail_mode == "console":
        print("\n>>> MODE TEST : SMTP non configure. Les codes 2FA s'afficheront ICI.\n", flush=True)
    yield


app = FastAPI(title="Cendres & Vapeur — API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",  # Vite peut prendre 5173, 5174…
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)
app.include_router(health.router)
app.include_router(auth.router)
