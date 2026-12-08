"""Modules de la colonie :
  - Bureau de poste (#16) : formulaire de contact envoyé par SMTP (Mailtrap / Gmail) ;
  - Journal des survivants (#17) : flux public des dernières actions ;
  - Planning : événements du mois + notes de quart persistées en SQL (consigne PDF).
"""
import os
import secrets
import time
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, EmailStr, Field

import journal
from config import ADMIN_EMAIL, SMTP_FROM
from database import db
from mailer import MailError, send_contact
from security import require

router = APIRouter(prefix="/api")

# =====================================================================
#  #16 — Bureau de poste
# =====================================================================
CONTACT_TO = os.getenv("CONTACT_TO") or ADMIN_EMAIL or SMTP_FROM  # boîte qui reçoit les missives
SUBJECTS = {"Ravitaillement", "Réclamation sur une commande", "Signalement de fuite", "Candidature à la Guilde"}
_last_sent: dict[str, float] = {}  # anti-spam : 1 missive / 30 s par adresse IP


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    mail: EmailStr
    subj: str
    msg: str = Field(min_length=10, max_length=5000)


@router.post("/contact", status_code=202)
def contact(body: ContactIn, request: Request):
    """Ouvert à tous (invités compris) : c'est le formulaire de contact public."""
    if body.subj not in SUBJECTS:
        raise HTTPException(status_code=422, detail="objet inconnu.")
    ip = request.client.host if request.client else "?"
    wait = int(_last_sent.get(ip, 0) + 30 - time.time())
    if wait > 0:
        raise HTTPException(status_code=429, detail=f"une missive vient de partir, réessayez dans {wait} s.")
    if not CONTACT_TO:
        raise HTTPException(status_code=503, detail="aucune boîte de réception configurée (CONTACT_TO dans server/.env).")

    ref = "msg_" + secrets.token_hex(3)
    try:
        send_contact(CONTACT_TO, body.name.strip(), body.mail, body.subj, body.msg.strip(), ref)
    except MailError as exc:
        raise HTTPException(status_code=502, detail=f"échec de l'envoi de la missive : {exc}") from exc
    _last_sent[ip] = time.time()
    journal.log(body.name.strip(), f"a expédié une missive : « {body.subj} ».")
    return {"id": ref}


# =====================================================================
#  #17 — Journal des survivants
# =====================================================================
@router.get("/logs")
def logs(limit: int = Query(default=60, ge=1, le=200)):
    """Flux public : visible par tous, y compris les invités."""
    return journal.recent(limit)


# =====================================================================
#  Planning : événements de la colonie + notes de quart
# =====================================================================
def _month_bounds(month: str) -> tuple[date, date]:
    try:
        year, mon = (int(x) for x in month.split("-"))
        start = date(year, mon, 1)
    except ValueError:
        raise HTTPException(status_code=422, detail="mois attendu au format AAAA-MM.") from None
    end = date(year + (mon == 12), mon % 12 + 1, 1)
    return start, end


@router.get("/events")
def events(month: str = Query(pattern=r"^\d{4}-\d{2}$")):
    start, end = _month_bounds(month)
    with db() as (_connection, cursor):
        cursor.execute(
            "SELECT id, event_type, title, event_date, event_time FROM colony_events "
            "WHERE event_date >= %s AND event_date < %s ORDER BY event_date, event_time",
            (start, end),
        )
        rows = cursor.fetchall()
    for row in rows:
        row["event_date"] = row["event_date"].isoformat()
        row["event_time"] = str(row["event_time"])[:5]  # TIME → "07:00"
    return rows


@router.get("/notes")
def notes(month: str = Query(pattern=r"^\d{4}-\d{2}$")):
    """Notes de quart du mois (lecture ouverte, comme le planning)."""
    start, end = _month_bounds(month)
    with db() as (_connection, cursor):
        cursor.execute(
            """SELECT n.id, n.note_date, n.shift, n.content, u.display_name AS author
               FROM shift_notes AS n JOIN users AS u ON u.id = n.user_id
               WHERE n.note_date >= %s AND n.note_date < %s ORDER BY n.note_date, n.shift, n.id""",
            (start, end),
        )
        rows = cursor.fetchall()
    for row in rows:
        row["note_date"] = row["note_date"].isoformat()
    return rows


class NoteIn(BaseModel):
    note_date: date
    shift: str = Field(pattern="^(matin|soir)$")
    content: str = Field(min_length=1, max_length=2000)


@router.post("/notes", status_code=201)
def save_note(body: NoteIn, user: dict = Depends(require(1))):
    """Une note par citoyen, par jour et par quart (contrainte UNIQUE de la table) :
    écrire à nouveau sur le même quart REMPLACE sa note précédente."""
    content = body.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="une note vide ne sert à personne.")
    with db() as (connection, cursor):
        cursor.execute(
            """INSERT INTO shift_notes (user_id, note_date, shift, content) VALUES (%s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE content = VALUES(content)""",
            (user["id"], body.note_date, body.shift, content),
        )
        connection.commit()
        cursor.execute(
            """SELECT n.id, n.note_date, n.shift, n.content, u.display_name AS author
               FROM shift_notes AS n JOIN users AS u ON u.id = n.user_id
               WHERE n.user_id = %s AND n.note_date = %s AND n.shift = %s""",
            (user["id"], body.note_date, body.shift),
        )
        row = cursor.fetchone()
    row["note_date"] = row["note_date"].isoformat()
    journal.log(user["name"], f"a consigné une note du quart du {body.shift} ({body.note_date:%d/%m}).", "info", user["id"])
    return row
