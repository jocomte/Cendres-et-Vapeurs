from sqlalchemy import BigInteger, Integer, MetaData, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

settings = get_settings()

# Noms de contraintes prévisibles
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# BIGINT en MySQL ; INTEGER en SQLite (sinon pas d'auto-incrément dans les tests)
BigId = BigInteger().with_variant(Integer, "sqlite")


def enable_sqlite_fk(engine) -> None:
    """SQLite ignore les clés étrangères par défaut : on les active (intégrité référentielle)."""
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()


def make_engine(url: str):
    if url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool  # une seule base en mémoire partagée (tests)
        engine = create_engine(url, **kwargs)
        enable_sqlite_fk(engine)
        return engine
    # MySQL : on vérifie la connexion avant usage et on la recycle (wait_timeout).
    # Le conteneur est à l'heure de Paris (TZ) : on force UTC pour les connexions de l'API,
    # afin que NOW()/CURRENT_TIMESTAMP et les dates écrites par Python soient dans le même fuseau.
    connect_args = {"init_command": "SET time_zone = '+00:00'"} if url.startswith("mysql") else {}
    return create_engine(url, pool_pre_ping=True, pool_recycle=3600, connect_args=connect_args)


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Classe mère de tous les modèles SQLAlchemy."""
    metadata = MetaData(naming_convention=NAMING)


def get_db():
    """Dépendance FastAPI : une session par requête, toujours refermée."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
