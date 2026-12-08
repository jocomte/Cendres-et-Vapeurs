"""Journal des survivants (#17) : c'est le SERVEUR qui écrit les entrées,
au moment où les actions ont vraiment lieu (le navigateur ne peut pas inventer de logs).

Table : survivor_journal_logs (actor_label, message, kind 'info' | 'ok' | 'alert').
"""
from users import _connect, _mysql_enabled


def log(actor: str, message: str, kind: str = "info", user_id: int | None = None) -> None:
    """Ajoute une entrée. Ne fait JAMAIS échouer l'action principale :
    si l'écriture du journal rate, on l'ignore (un log ne vaut pas une commande perdue)."""
    if not _mysql_enabled():
        return
    try:
        connection = _connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO survivor_journal_logs (user_id, actor_label, message, kind) VALUES (%s, %s, %s, %s)",
                (user_id, actor[:100], message, kind),
            )
            connection.commit()
            cursor.close()
        finally:
            connection.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[journal] entrée non enregistrée : {exc}", flush=True)


def recent(limit: int = 60) -> list[dict]:
    """Les dernières entrées, de la plus récente à la plus ancienne."""
    if not _mysql_enabled():
        return []
    connection = _connect()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, actor_label, message, kind, created_at FROM survivor_journal_logs ORDER BY created_at DESC, id DESC LIMIT %s",
            (limit,),
        )
        rows = cursor.fetchall()
        cursor.close()
    finally:
        connection.close()
    for row in rows:
        row["created_at"] = row["created_at"].isoformat()
    return rows
