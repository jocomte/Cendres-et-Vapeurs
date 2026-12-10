"""Modules de la colonie :
  - Bureau de poste (#16) : formulaire de contact envoyé par SMTP ;
  - Journal des survivants (#17) : flux public des dernières actions ;
  - Planning (#12) : éphémérides du mois + notes de quart persistées en SQL.

  POST   /api/contact                 tout le monde (formulaire public), 1 missive / 30 s par IP
  GET    /api/logs?limit=60           tout le monde
  GET    /api/events?month=AAAA-MM    tout le monde
  POST   /api/events                  Éditeur+
  PUT    /api/events/{id}             Éditeur+
  DELETE /api/events/{id}             Éditeur+
  GET    /api/notes?month=AAAA-MM     tout le monde
  POST   /api/notes                   Utilisateur+ (une note par citoyen, jour et quart : un 2e envoi la remplace)
  PUT    /api/notes/{id}              l'auteur, ou un Administrateur
  DELETE /api/notes/{id}              l'auteur, ou un Administrateur

Fusion : formes de réponse du serveur de mamad (lues par le front : event_type, event_date, note_date…)
et routes d'écriture de la branche planning. En entrée, les deux noms sont acceptés
(`event_type` ou `type`, `event_date` ou `date`, `event_time` ou `time`, `note_date` ou `date`).
"""
import secrets
import time as clock
from datetime import date, datetime, time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import AliasChoices, BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import ratelimit as rl
from app.core.config import get_settings
from app.core.deps import get_current_user_optional, require_role
from app.core.roles import Role, role_of
from app.db.session import get_db
from app.models import ColonyEvent, ShiftNote, User
from app.services import journal, mailer

router = APIRouter(prefix="/api", tags=["colonie"])
MONTH = Query(pattern=r"^\d{4}-\d{2}$")


# =====================================================================
#  #16 — Bureau de poste
# =====================================================================
SUBJECTS = {"Ravitaillement", "Réclamation sur une commande", "Signalement de fuite", "Candidature à la Guilde"}
CONTACT_COOLDOWN = 30
JOURNAL_ACTOR = "Bureau de poste"


def _one_line(text: str, limit: int = 40) -> str:
    """Nom tel que saisi, sur une ligne et raccourci : pas de faux message glissé après un retour à la ligne."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"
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
        raise HTTPException(422, "objet inconnu.")
    ip = rl.client_ip(request)  # IP réelle, même derrière le proxy de Vite (sinon limite commune à tous)
    wait = int(_last_sent.get(ip, 0) + CONTACT_COOLDOWN - clock.time())
    if wait > 0:
        raise HTTPException(429, f"une missive vient de partir, réessayez dans {wait} s.")
    rl.ensure_allowed(rl.MAIL_GLOBAL, "*", "le télégraphe est saturé")  # quota Gmail partagé avec la 2FA
    inbox = get_settings().contact_inbox
    if not inbox:
        raise HTTPException(503, "aucune boîte de réception configurée (CONTACT_TO dans backend/.env).")
    ref = "msg_" + secrets.token_hex(3)
    try:
        mailer.send_contact(inbox, body.name.strip(), body.mail, body.subj, body.msg.strip(), ref)
    except mailer.MailError as exc:
        raise HTTPException(502, f"échec de l'envoi de la missive : {exc}") from exc
    _last_sent[ip] = clock.time()
    rl.limiter.add(rl.MAIL_GLOBAL, "*")
    # Le nom du formulaire est libre (« Moniteur », « ALERTE ROUGE »…) : il n'est jamais affiché comme auteur.
    # L'entrée est signée « Bureau de poste » et le nom, cité entre guillemets, est marqué non vérifié.
    journal.log(JOURNAL_ACTOR, f"missive « {body.subj} » reçue de « {_one_line(body.name)} » (nom non vérifié).")
    return {"id": ref}


# =====================================================================
#  #17 — Journal des survivants
# =====================================================================
@router.get("/logs")
def logs(limit: int = Query(default=60, ge=1, le=200), db: Session = Depends(get_db)):
    """Flux public : visible par tous, y compris les invités."""
    return journal.recent(db, limit)


# =====================================================================
#  #12 — Planning : éphémérides
# =====================================================================
EventType = Literal["ravitaillement", "maintenance", "couvre_feu", "conseil", "alerte", "filtres"]
Shift = Literal["matin", "soir"]

# Titre et heure proposés quand le front n'en envoie pas (branche planning)
EVENT_DEFAULTS = {
    "ravitaillement": ("Ravitaillement — convoi nord", "07:00"),
    "maintenance": ("Maintenance de la chaudière B", "10:00"),
    "couvre_feu": ("Couvre-feu renforcé", "21:00"),
    "conseil": ("Séance du Grand Conseil", "15:00"),
    "alerte": ("Exercice d'alerte soufre", "18:00"),
    "filtres": ("Inspection des filtres à air", "09:00"),
}


def month_bounds(month: str) -> tuple[date, date]:
    try:
        year, mon = (int(x) for x in month.split("-"))
        start = date(year, mon, 1)
    except ValueError:
        raise HTTPException(422, "mois attendu au format AAAA-MM.") from None
    return start, date(year + (mon == 12), mon % 12 + 1, 1)


def hhmm(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value else None


class EventIn(BaseModel):
    event_type: EventType = Field(validation_alias=AliasChoices("event_type", "type"))
    event_date: date = Field(validation_alias=AliasChoices("event_date", "date"))
    event_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$",
                                   validation_alias=AliasChoices("event_time", "time"))
    title: str | None = Field(default=None, max_length=255)

    def values(self) -> dict:
        title, default_time = EVENT_DEFAULTS[self.event_type]
        return {"event_type": self.event_type, "event_date": self.event_date,
                "title": (self.title or "").strip() or title,
                "event_time": datetime.strptime(self.event_time or default_time, "%H:%M").time()}


def event_out(e: ColonyEvent) -> dict:
    return {"id": e.id, "event_type": e.event_type, "title": e.title, "event_date": e.event_date.isoformat(),
            "event_time": hhmm(e.event_time), "created_by": e.created_by}


def _event(db: Session, event_id: int) -> ColonyEvent:
    event = db.get(ColonyEvent, event_id)
    if event is None:
        raise HTTPException(404, "événement introuvable.")
    return event


@router.get("/events")
def list_events(month: str = MONTH, db: Session = Depends(get_db)):
    start, end = month_bounds(month)
    rows = db.scalars(select(ColonyEvent).where(ColonyEvent.event_date >= start, ColonyEvent.event_date < end)
                      .order_by(ColonyEvent.event_date, ColonyEvent.event_time, ColonyEvent.id))
    return [event_out(e) for e in rows]


@router.post("/events", status_code=201)
def create_event(body: EventIn, editor: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    event = ColonyEvent(**body.values(), created_by=editor.id)
    db.add(event)
    db.commit()
    journal.log(editor.display_name, f"a inscrit au planning : {event.title} ({event.event_date:%d/%m}).",
                "info", editor.id)
    return event_out(event)


@router.put("/events/{event_id}")
def update_event(event_id: int, body: EventIn, _: User = Depends(require_role(Role.EDITOR)),
                 db: Session = Depends(get_db)):
    event = _event(db, event_id)
    for field, value in body.values().items():
        setattr(event, field, value)
    db.commit()
    return event_out(event)


@router.delete("/events/{event_id}", status_code=204)
def delete_event(event_id: int, _: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    db.delete(_event(db, event_id))
    db.commit()
    return Response(status_code=204)


# =====================================================================
#  #12 — Planning : notes de quart
# =====================================================================
class NoteIn(BaseModel):
    note_date: date = Field(validation_alias=AliasChoices("note_date", "date"))
    shift: Shift
    content: str = Field(min_length=1, max_length=2000)


class NoteUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


def _clean(content: str) -> str:
    content = content.strip()
    if not content:
        raise HTTPException(422, "une note vide ne sert à personne.")
    return content


def note_out(note: ShiftNote, author: str | None, viewer: User | None = None) -> dict:
    return {"id": note.id, "user_id": note.user_id, "note_date": note.note_date.isoformat(), "shift": note.shift,
            "content": note.content, "author": author or "Citoyen effacé",
            "updated_at": note.updated_at.isoformat(timespec="minutes") if note.updated_at else None,
            # true si le citoyen connecté peut modifier / supprimer cette note
            "mine": bool(viewer and (viewer.id == note.user_id or role_of(viewer) >= Role.ADMIN))}


def _note(db: Session, note_id: int) -> ShiftNote:
    note = db.get(ShiftNote, note_id)
    if note is None:
        raise HTTPException(404, "note introuvable.")
    return note


def _own_note(db: Session, note_id: int, user: User) -> ShiftNote:
    note = _note(db, note_id)
    if note.user_id != user.id and role_of(user) < Role.ADMIN:
        raise HTTPException(403, "seul l'auteur de la note peut la modifier.")
    return note


def _author(db: Session, note: ShiftNote) -> str | None:
    return db.scalar(select(User.display_name).where(User.id == note.user_id))


@router.get("/notes")
def list_notes(month: str = MONTH, viewer: User | None = Depends(get_current_user_optional),
               db: Session = Depends(get_db)):
    start, end = month_bounds(month)
    rows = db.execute(select(ShiftNote, User.display_name).join(User, User.id == ShiftNote.user_id)
                      .where(ShiftNote.note_date >= start, ShiftNote.note_date < end)
                      .order_by(ShiftNote.note_date, ShiftNote.shift, ShiftNote.id)).all()
    return [note_out(n, name, viewer) for n, name in rows]


@router.post("/notes", status_code=201)
def save_note(body: NoteIn, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    """Une note par citoyen, par jour et par quart (contrainte UNIQUE) : écrire à nouveau
    sur le même quart REMPLACE la note précédente."""
    content = _clean(body.content)
    mine = (ShiftNote.user_id == user.id, ShiftNote.note_date == body.note_date, ShiftNote.shift == body.shift)
    note = db.scalar(select(ShiftNote).where(*mine))
    if note is None:
        note = ShiftNote(user_id=user.id, note_date=body.note_date, shift=body.shift, content=content)
        db.add(note)
        try:
            db.commit()
        except IntegrityError:  # double envoi simultané : l'autre requête a créé la note
            db.rollback()
            note = db.scalar(select(ShiftNote).where(*mine))
            note.content = content
            db.commit()
    else:
        note.content = content
        db.commit()
    journal.log(user.display_name, f"a consigné une note du quart du {body.shift} ({body.note_date:%d/%m}).",
                "info", user.id)
    return note_out(note, user.display_name, user)


@router.put("/notes/{note_id}")
def update_note(note_id: int, body: NoteUpdate, user: User = Depends(require_role(Role.USER)),
                db: Session = Depends(get_db)):
    note = _own_note(db, note_id, user)
    note.content = _clean(body.content)
    db.commit()
    return note_out(note, _author(db, note), user)


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    db.delete(_own_note(db, note_id, user))
    db.commit()
    return Response(status_code=204)
