"""Petit utilitaire de connexion MySQL pour les routes de la boutique et du télégraphe."""
from contextlib import contextmanager

from fastapi import HTTPException

from users import _connect, _mysql_enabled


@contextmanager
def db():
    """with db() as (connection, cursor): ...  (curseur qui renvoie des dictionnaires)

    La connexion est toujours refermée, même en cas d'erreur.
    Sans MySQL configuré, la boutique n'est pas disponible (503)."""
    if not _mysql_enabled():
        raise HTTPException(status_code=503, detail="base MySQL non configurée (lancez docker compose up -d).")
    connection = _connect()
    cursor = connection.cursor(dictionary=True)
    try:
        yield connection, cursor
    except Exception:
        connection.rollback()  # transaction annulée : la base reste cohérente
        raise
    finally:
        cursor.close()
        connection.close()
