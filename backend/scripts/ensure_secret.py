"""Donne à backend/.env une clé de signature des jetons (SECRET_KEY) propre à ce PC.

Appelé par start-server.bat. Si SECRET_KEY est absente, vide ou connue (« change-me »…), on la remplace
par une clé aléatoire de 64 caractères. Une clé déjà solide n'est jamais touchée (les sessions restent
valables). La clé n'est jamais affichée.

Usage : python scripts/ensure_secret.py [chemin/vers/.env]
"""
import re
import secrets
import sys
from pathlib import Path

WEAK = {"", "change-me", "changeme", "secret", "secret-key", "your-secret-key", "dev"}
MIN_LENGTH = 32


def main(path: Path) -> int:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    match = re.search(r"^SECRET_KEY=(.*)$", text, flags=re.MULTILINE)
    current = match.group(1).strip().strip("\"'") if match else ""
    if current.lower() not in WEAK and len(current) >= MIN_LENGTH:
        return 0
    line = f"SECRET_KEY={secrets.token_urlsafe(48)}"
    if match:
        text = text[:match.start()] + line + text[match.end():]
    else:
        text += ("" if text.endswith("\n") or not text else "\n") + line + "\n"
    path.write_text(text, encoding="utf-8")
    print(f"Nouvelle SECRET_KEY aleatoire ecrite dans {path} (cle publique ou trop courte remplacee).")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else ".env")))
