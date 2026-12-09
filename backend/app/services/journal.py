"""Journal des survivants (#17) : c'est le SERVEUR qui écrit les entrées, au moment où les actions
ont vraiment lieu (le navigateur ne peut pas inventer de logs). Repris de server/journal.py (mamad).

Table : survivor_journal_logs (actor_label, message, kind 'info' | 'ok' | 'alert').
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import session as db_session
from app.models import SurvivorJournalLog

logger = logging.getLogger("cendres")
KINDS = ("info", "ok", "alert")


def log(actor: str, message: str, kind: str = "info", user_id: int | None = None) -> None:
    """Ajoute une entrée dans SA PROPRE session : ne fait JAMAIS échouer l'action principale
    (un log raté ne vaut pas une commande perdue) et n'interfère pas avec sa transaction."""
    try:
        with db_session.SessionLocal() as db:
            db.add(SurvivorJournalLog(user_id=user_id, actor_label=(actor or "Inconnu")[:100], message=message,
                                      kind=kind if kind in KINDS else "info"))
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("[journal] entrée non enregistrée : %s", exc)


def entry_out(row: SurvivorJournalLog) -> dict:
    return {"id": row.id, "actor_label": row.actor_label, "message": row.message, "kind": row.kind,
            "created_at": row.created_at.isoformat() if row.created_at else None}


def recent(db: Session, limit: int = 60) -> list[dict]:
    """Les dernières entrées, de la plus récente à la plus ancienne."""
    rows = db.scalars(select(SurvivorJournalLog)
                      .order_by(SurvivorJournalLog.created_at.desc(), SurvivorJournalLog.id.desc()).limit(limit))
    return [entry_out(r) for r in rows]
