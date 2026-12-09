"""Gestion des citoyens (onglet Utilisateurs du dashboard), reprise du serveur de mamad.

  GET   /api/users              → comptes actifs, du rôle le plus haut au plus bas (Éditeur+)
  PATCH /api/users/{id}/role    → {role}  change le rôle d'un compte              (Administrateur)
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_role
from app.core.roles import ROLE_ID, Role, role_code
from app.db.session import get_db
from app.models import RoleRecord, User
from app.services import accounts, journal

router = APIRouter(prefix="/api/users", tags=["users"])


class RoleIn(BaseModel):
    role: str


def user_out(u: User) -> dict:
    return {"id": u.id, "display_name": u.display_name, "email": u.email, "role": role_code(u),
            "two_factor_enabled": u.two_factor_enabled, "last_login_at": u.last_login_at,
            "created_at": u.created_at}


@router.get("")
def list_users(_: User = Depends(require_role(Role.EDITOR)), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).join(RoleRecord, RoleRecord.id == User.role_id)
                      .where(User.is_active.is_(True)).order_by(RoleRecord.level.desc(), User.display_name))
    return [user_out(u) for u in rows]


@router.patch("/{user_id}/role")
def change_role(user_id: int, body: RoleIn, me: User = Depends(require_role(Role.ADMIN)),
                db: Session = Depends(get_db)):
    if body.role not in ROLE_ID:
        raise HTTPException(422, "rôle inconnu.")
    target = db.get(User, user_id)
    if target is None or not target.is_active:
        raise HTTPException(404, "citoyen introuvable.")
    if target.id == me.id:
        raise HTTPException(403, "vous ne pouvez pas modifier votre propre rôle.")
    admin_email = get_settings().admin_email
    if admin_email and target.email == accounts.normalize_email(admin_email):
        raise HTTPException(403, "le compte administrateur principal est défini dans backend/.env.")
    target.role_id = ROLE_ID[body.role]
    db.commit()
    journal.log(me.display_name, f"a changé le rôle de {target.display_name} en {body.role}.", "info", me.id)
    return {"ok": True, **user_out(db.get(User, user_id))}
