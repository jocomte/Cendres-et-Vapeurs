"""Configuration commune des tests : base SQLite en mémoire, rôles de référence, e-mails capturés.
Les variables d'environnement sont posées AVANT l'import de l'application : elles priment sur .env,
donc les tests ne touchent jamais à la vraie base MySQL ni à un vrai serveur SMTP."""
import os

os.environ.update({
    "APP_ENV": "dev",
    "DATABASE_URL": "sqlite://",
    "SECRET_KEY": "cle-de-test-suffisamment-longue-pour-hs256-0123456789",
    "SMTP_HOST": "smtp.gmail.com",
    "SMTP_USER": "",
    "SMTP_PASSWORD": "",
    "ADMIN_EMAIL": "",
    "ADMIN_PASSWORD": "",
    "DOCS_ENABLED": "false",
})

import pytest  # noqa: E402

from app.core.passwords import hash_password  # noqa: E402
from app.core.ratelimit import limiter  # noqa: E402
from app.core.roles import ROLE_ID  # noqa: E402
from app.core.security import reset_revocations  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.models import RoleRecord, User  # noqa: E402
from app.services import mailer  # noqa: E402

ROLES = [(1, "invite", "Invité", 0), (2, "user", "Utilisateur", 1),
         (3, "editor", "Éditeur", 2), (4, "admin", "Administrateur", 3)]
PASSWORD = "StrongPass1"


@pytest.fixture(autouse=True)
def database():
    """Tables recréées pour chaque test, avec les 4 rôles de seed.sql."""
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        s.add_all(RoleRecord(id=i, code=c, label=lb, level=lv) for i, c, lb, lv in ROLES)
        s.commit()
    limiter.reset()  # compteurs anti force brute remis à zéro : chaque test part d'un état neuf
    reset_revocations()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


@pytest.fixture
def make_user(db):
    def _make(role="user", email=None, password=PASSWORD, password_hash=None, active=True):
        u = User(display_name=role.capitalize(), email=email or f"{role}@zone-franche.org",
                 password_hash=password_hash or hash_password(password), role_id=ROLE_ID[role], is_active=active)
        db.add(u)
        db.commit()
        return u.id
    return _make


@pytest.fixture
def mails(monkeypatch):
    """Capture les codes 2FA « envoyés » : {adresse: dernier code}."""
    sent = {}
    monkeypatch.setattr(mailer, "send_otp", lambda to, code: sent.__setitem__(to, code))
    return sent
