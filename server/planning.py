"""Planning de la colonie : éphémérides (colony_events) et notes de quart (shift_notes).

Routes (préfixe /api) :
  GET    /events?month=AAAA-MM     tout le monde, même les invités
  POST   /events                   Éditeur ou Administrateur
  PUT    /events/{id}              Éditeur ou Administrateur
  DELETE /events/{id}              Éditeur ou Administrateur

  GET    /notes?month=AAAA-MM      tout le monde
  POST   /notes                    Utilisateur connecté (la note est liée à SON id citoyen)
  PUT    /notes/{id}               l'auteur de la note, ou un Administrateur
  DELETE /notes/{id}               l'auteur de la note, ou un Administrateur

Une seule note par citoyen, par jour et par quart (matin / soir) : un deuxième
POST sur le même quart met à jour la note existante au lieu d'en créer une autre.
"""
from datetime import date, datetime, time as dtime, timedelta
from typing import Literal

import jwt
import mysql.connector
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from config import JWT_SECRET
from users import _connect

router = APIRouter(prefix="/api")

LEVEL = {"invite": 0, "user": 1, "editor": 2, "admin": 3}

EventType = Literal["ravitaillement", "maintenance", "couvre_feu", "conseil", "alerte", "filtres"]
Shift = Literal["matin", "soir"]

# Titre et heure proposés quand le front n'en envoie pas
DEFAULTS = {
    "ravitaillement": ("Ravitaillement — convoi nord", "07:00"),
    "maintenance": ("Maintenance de la chaudière B", "10:00"),
    "couvre_feu": ("Couvre-feu renforcé", "21:00"),
    "conseil": ("Séance du Grand Conseil", "15:00"),
    "alerte": ("Exercice d'alerte soufre", "18:00"),
    "filtres": ("Inspection des filtres à air", "09:00"),
}


# ---------- Citoyen connecté (lu dans le jeton JWT) ----------
class Citizen(BaseModel):
    id: int
    email: str
    name: str
    role: str

    @property
    def level(self) -> int:
        return LEVEL.get(self.role, 0)


def current_citizen(authorization: str | None = Header(default=None)) -> Citizen:
    """Vérifie le jeton « Authorization: Bearer … » et retrouve l'id du citoyen en base."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="connexion requise.")
    try:
        claims = jwt.decode(authorization[7:], JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="session expirée, reconnectez-vous.") from None

    row = _query_one(
        """SELECT u.id, u.email, u.display_name AS name, r.code AS role
           FROM users u JOIN roles r ON r.id = u.role_id
           WHERE u.email = %s AND u.is_active""",
        (claims.get("sub", ""),),
    )
    if not row:
        raise HTTPException(status_code=401, detail="compte introuvable ou désactivé.")
    return Citizen(**row)


def optional_citizen(authorization: str | None = Header(default=None)) -> Citizen | None:
    """Comme current_citizen, mais renvoie None pour un invité au lieu de refuser."""
    if not authorization:
        return None
    try:
        return current_citizen(authorization)
    except HTTPException:
        return None


def require_level(minimum: int, message: str):
    def check(citizen: Citizen = Depends(current_citizen)) -> Citizen:
        if citizen.level < minimum:
            raise HTTPException(status_code=403, detail=message)
        return citizen
    return check


writer = require_level(1, "accréditation Utilisateur requise pour consigner une note.")
editor = require_level(2, "réservé aux éditeurs et administrateurs.")


# ---------- Accès MySQL ----------
def _query(sql: str, params: tuple = ()) -> list[dict]:
    connection = _connect()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        connection.close()


def _query_one(sql: str, params: tuple = ()) -> dict | None:
    rows = _query(sql, params)
    return rows[0] if rows else None


def _execute(sql: str, params: tuple = ()) -> int:
    """Exécute une écriture et renvoie l'id inséré (ou le nombre de lignes touchées)."""
    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(sql, params)
        except mysql.connector.Error as exc:
            if exc.sqlstate == "45000":  # trigger enforce_min_role : rôle insuffisant en base
                raise HTTPException(status_code=403, detail=exc.msg) from None
            raise
        connection.commit()
        return cursor.lastrowid or cursor.rowcount
    finally:
        connection.close()


def _month_range(month: str) -> tuple[date, date]:
    start = datetime.strptime(month, "%Y-%m").date()
    end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return start, end


def _hhmm(value) -> str:
    """MySQL renvoie une colonne TIME sous forme de timedelta."""
    if isinstance(value, timedelta):
        minutes = int(value.total_seconds()) // 60
        return f"{minutes // 60:02d}:{minutes % 60:02d}"
    if isinstance(value, dtime):
        return value.strftime("%H:%M")
    return str(value)[:5]


# ---------- Éphémérides ----------
class EventIn(BaseModel):
    type: EventType
    date: date
    time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    title: str | None = Field(default=None, max_length=255)


def _event_out(row: dict) -> dict:
    return {
        "id": row["id"],
        "type": row["event_type"],
        "title": row["title"],
        "date": row["event_date"].isoformat(),
        "time": _hhmm(row["event_time"]),
        "created_by": row["created_by"],
    }


def _get_event(event_id: int) -> dict:
    row = _query_one("SELECT * FROM colony_events WHERE id = %s", (event_id,))
    if not row:
        raise HTTPException(status_code=404, detail="événement introuvable.")
    return row


@router.get("/events")
def list_events(month: str = Query(pattern=r"^\d{4}-\d{2}$")):
    start, end = _month_range(month)
    rows = _query(
        """SELECT * FROM colony_events
           WHERE event_date >= %s AND event_date < %s
           ORDER BY event_date, event_time""",
        (start, end),
    )
    return [_event_out(r) for r in rows]


@router.post("/events", status_code=201)
def create_event(body: EventIn, citizen: Citizen = Depends(editor)):
    title, default_time = DEFAULTS[body.type]
    event_id = _execute(
        """INSERT INTO colony_events (event_type, title, event_date, event_time, created_by)
           VALUES (%s, %s, %s, %s, %s)""",
        (body.type, (body.title or "").strip() or title, body.date, body.time or default_time, citizen.id),
    )
    return _event_out(_get_event(event_id))


@router.put("/events/{event_id}")
def update_event(event_id: int, body: EventIn, _: Citizen = Depends(editor)):
    _get_event(event_id)
    title, default_time = DEFAULTS[body.type]
    _execute(
        """UPDATE colony_events SET event_type = %s, title = %s, event_date = %s, event_time = %s
           WHERE id = %s""",
        (body.type, (body.title or "").strip() or title, body.date, body.time or default_time, event_id),
    )
    return _event_out(_get_event(event_id))


@router.delete("/events/{event_id}", status_code=204)
def delete_event(event_id: int, _: Citizen = Depends(editor)):
    _get_event(event_id)
    _execute("DELETE FROM colony_events WHERE id = %s", (event_id,))


# ---------- Notes de quart ----------
class NoteIn(BaseModel):
    date: date
    shift: Shift
    content: str = Field(min_length=1, max_length=2000)


class NoteUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


NOTE_SELECT = """SELECT n.id, n.user_id, n.note_date, n.shift, n.content, n.updated_at,
                        u.display_name AS author
                 FROM shift_notes n JOIN users u ON u.id = n.user_id"""


def _note_out(row: dict, viewer: Citizen | None = None) -> dict:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "author": row["author"],
        "date": row["note_date"].isoformat(),
        "shift": row["shift"],
        "content": row["content"],
        "updated_at": row["updated_at"].isoformat(timespec="minutes"),
        # true si le citoyen connecté peut modifier / supprimer cette note
        "mine": bool(viewer and (viewer.id == row["user_id"] or viewer.level >= LEVEL["admin"])),
    }


def _get_note(note_id: int) -> dict:
    row = _query_one(f"{NOTE_SELECT} WHERE n.id = %s", (note_id,))
    if not row:
        raise HTTPException(status_code=404, detail="note introuvable.")
    return row


def _own_note(note_id: int, citizen: Citizen) -> dict:
    row = _get_note(note_id)
    if row["user_id"] != citizen.id and citizen.level < LEVEL["admin"]:
        raise HTTPException(status_code=403, detail="seul l'auteur de la note peut la modifier.")
    return row


@router.get("/notes")
def list_notes(
    month: str = Query(pattern=r"^\d{4}-\d{2}$"),
    viewer: Citizen | None = Depends(optional_citizen),
):
    start, end = _month_range(month)
    rows = _query(
        f"""{NOTE_SELECT}
            WHERE n.note_date >= %s AND n.note_date < %s
            ORDER BY n.note_date, FIELD(n.shift, 'matin', 'soir'), n.updated_at""",
        (start, end),
    )
    return [_note_out(r, viewer) for r in rows]


@router.post("/notes", status_code=201)
def create_note(body: NoteIn, citizen: Citizen = Depends(writer)):
    content = body.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="une note vide ne sert à personne.")
    # Une note par citoyen, par jour et par quart : on met à jour si elle existe déjà
    _execute(
        """INSERT INTO shift_notes (user_id, note_date, shift, content) VALUES (%s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE content = VALUES(content)""",
        (citizen.id, body.date, body.shift, content),
    )
    row = _query_one(
        f"{NOTE_SELECT} WHERE n.user_id = %s AND n.note_date = %s AND n.shift = %s",
        (citizen.id, body.date, body.shift),
    )
    return _note_out(row, citizen)


@router.put("/notes/{note_id}")
def update_note(note_id: int, body: NoteUpdate, citizen: Citizen = Depends(writer)):
    _own_note(note_id, citizen)
    content = body.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="une note vide ne sert à personne.")
    _execute("UPDATE shift_notes SET content = %s WHERE id = %s", (content, note_id))
    return _note_out(_get_note(note_id), citizen)


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, citizen: Citizen = Depends(writer)):
    _own_note(note_id, citizen)
    _execute("DELETE FROM shift_notes WHERE id = %s", (note_id,))
