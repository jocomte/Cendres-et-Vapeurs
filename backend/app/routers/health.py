from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["health"])


# /api/health : passe par le proxy Vite du front (comme le serveur de mamad)
@router.get("/health")
@router.get("/api/health")
def health(db: Session = Depends(get_db)):
    """Vérifie que l'API tourne ET que la base répond."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Base de données injoignable.")
    return {"status": "ok", "database": "up", "mail_mode": get_settings().mail_mode}
