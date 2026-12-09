from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration lue depuis les variables d'environnement / le fichier .env."""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    # Base MySQL du docker-compose (schéma : database/mysql/schema.sql)
    database_url: str = "mysql+pymysql://cendres_app:local-dev-app@127.0.0.1:3307/cendres_et_vapeurs?charset=utf8mb4"
    # Front React (Vite) : port 5173 par défaut
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120  # 2 h, comme le serveur de mamad

    # --- E-mail du code 2FA (SMTP) ---
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_security: str = "starttls"  # starttls (587) | ssl (465) | none

    # --- Code 2FA ---
    otp_ttl_seconds: int = 300       # expire au bout de 5 minutes
    otp_max_attempts: int = 5        # au-delà, il faut redemander un code
    otp_resend_cooldown: int = 30    # délai minimum entre deux envois

    # --- Compte administrateur provisionné au démarrage (facultatif) ---
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Administrateur"

    # --- Bureau de poste (#16) : boîte qui reçoit les missives du formulaire de contact ---
    contact_to: str = ""             # vide : ADMIN_EMAIL, sinon l'expéditeur SMTP

    # --- Journal d'accès (#6) : une ligne access_logs par requête /api ---
    access_log_enabled: bool = True

    @model_validator(mode="after")
    def _refuse_default_secret_outside_dev(self):
        if self.app_env != "dev" and self.secret_key == "change-me":
            raise ValueError("SECRET_KEY par défaut interdite hors environnement dev.")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def smtp_password_clean(self) -> str:
        # Google affiche le mot de passe d'application avec des espaces
        return self.smtp_password.replace(" ", "") if "gmail" in self.smtp_host else self.smtp_password

    @property
    def smtp_sender(self) -> str:
        return self.smtp_from or self.smtp_user

    @property
    def contact_inbox(self) -> str:
        return self.contact_to or self.admin_email or self.smtp_sender

    @property
    def mail_mode(self) -> str:
        """« console » : le code s'affiche dans le terminal (SMTP Gmail non configuré) ; sinon « smtp »."""
        placeholder = (not self.smtp_user or self.smtp_user.startswith("votre.adresse")
                       or self.smtp_password_clean.strip("x") == "")
        return "console" if placeholder and "gmail" in self.smtp_host else "smtp"


@lru_cache
def get_settings() -> Settings:
    return Settings()
