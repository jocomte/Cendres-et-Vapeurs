"""Configuration lue dans server/.env (jamais committé : il contient le mot de passe SMTP)."""
import os
import secrets
import warnings

from dotenv import load_dotenv

load_dotenv()

# --- SMTP -------------------------------------------------------------
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
if "gmail" in SMTP_HOST:
    SMTP_PASSWORD = SMTP_PASSWORD.replace(" ", "")  # Google affiche le mot de passe d'application avec des espaces
SMTP_FROM = os.getenv("SMTP_FROM") or SMTP_USER
# starttls (port 587) | ssl (port 465) | none (serveur de test local)
SMTP_SECURITY = os.getenv("SMTP_SECURITY", "starttls").lower()

# Mode d'envoi : "smtp" si des identifiants sont renseignés, sinon "console"
# (mode test : le code s'affiche dans le terminal du serveur au lieu d'être envoyé).
_placeholder = not SMTP_USER or SMTP_USER.startswith("votre.adresse") or SMTP_PASSWORD.replace(" ", "").strip("x") == ""
MAIL_MODE = "console" if (_placeholder and "gmail" in SMTP_HOST) else "smtp"

# --- Jeton JWT --------------------------------------------------------
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    JWT_SECRET = secrets.token_urlsafe(32)
    warnings.warn("JWT_SECRET absent du .env : clé temporaire générée (les sessions sautent au redémarrage).")
JWT_MINUTES = int(os.getenv("JWT_MINUTES", "120"))

# --- Code 2FA ---------------------------------------------------------
OTP_TTL = 5 * 60          # le code expire au bout de 5 minutes
OTP_MAX_ATTEMPTS = 5      # au-delà, il faut redemander un code
RESEND_COOLDOWN = 30      # délai minimum entre deux envois (anti-spam)

# --- Divers -----------------------------------------------------------
FRONT_ORIGIN = os.getenv("FRONT_ORIGIN", "http://localhost:5173")
# Compte administrateur unique : connexion avec CET e-mail + CE mot de passe → rôle admin.
# Tous les autres comptes (créés via l'inscription) ont le rôle « user ».
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
ADMIN_NAME = os.getenv("ADMIN_NAME", "Administrateur")

# --- MySQL (facultatif : sans MYSQL_HOST, les comptes restent dans users.json) ---
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1").strip()
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3307"))
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "cendres_et_vapeurs")
MYSQL_USER = os.getenv("MYSQL_USER", "cendres_app")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "local-dev-app")
