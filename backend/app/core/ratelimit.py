"""Limitation du nombre d'essais (anti force brute, anti bombardement d'e-mails, anti emballement de la bourse).

Fenêtre glissante gardée en mémoire : suffisant pour un seul processus uvicorn (le cas du projet).
Avec plusieurs processus, il faudrait un stockage partagé (Redis…) : chaque processus aurait sinon son compteur.

Chaque règle porte un nom, un plafond et une durée de fenêtre. La clé précise QUI est compté :
une adresse IP, une adresse e-mail, un compte, ou « tout » pour un plafond global."""
import math
import threading
import time
from collections import deque
from dataclasses import dataclass

from fastapi import HTTPException, Request

from app.core.config import get_settings
from app.core.errors import error_response


@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    window: int  # secondes


MINUTE, HOUR, DAY = 60, 3600, 86400

# --- Authentification ---
LOGIN_IP = Rule("login-ip", 30, 10 * MINUTE)              # essais de mot de passe par IP
LOGIN_FAIL_EMAIL = Rule("login-fail-email", 5, 15 * MINUTE)  # échecs par compte → blocage temporaire
VERIFY_IP = Rule("verify-ip", 30, 10 * MINUTE)            # essais de code 2FA par IP
VERIFY_FAIL_EMAIL = Rule("verify-fail-email", 10, 15 * MINUTE)  # échecs de code par compte, tous codes confondus
REGISTER_IP = Rule("register-ip", 5, HOUR)                # créations de compte par IP

# --- E-mails (codes 2FA, réinitialisation) ---
MAIL_REQUEST_IP = Rule("mail-request-ip", 20, HOUR)       # demandes d'envoi par IP (adresse existante ou non)
MAIL_EMAIL = Rule("mail-email", 6, HOUR)                  # e-mails réellement envoyés à une même adresse
MAIL_GLOBAL = Rule("mail-global", 300, DAY)               # garde-fou du quota Gmail (≈ 500/jour)

# --- Boutique ---
PROMO_USER = Rule("promo-user", 20, 10 * MINUTE)          # essais de code promo par compte
PRODUCT_VIEW_IP = Rule("product-view-ip", 120, MINUTE)    # consultations de fiches par IP
PRICE_BUMP = Rule("price-bump", 1, 10 * MINUTE)           # hausse du cours : 1 par IP et par produit

# --- Temps réel ---
TELEGRAPH_USER = Rule("telegraph-user", 30, MINUTE)       # messages du télégraphe par compte
AIR_ACTION_USER = Rule("air-action-user", 6, 10 * MINUTE)  # éruptions + ventilations par compte
ORDER_USER = Rule("order-user", 10, HOUR)                 # commandes validées par compte
LIKE_JOURNAL = Rule("like-journal", 1, DAY)               # un vote ne s'inscrit au journal qu'une fois par jour
API_IP = Rule("api-ip", 240, MINUTE)                      # toutes les requêtes /api, par IP (le front en fait ~45/min)


class RateLimiter:
    MAX_KEYS = 100_000  # au-delà, on purge les compteurs expirés (protège la mémoire)

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(rule: Rule, who: str) -> str:
        return f"{rule.name}:{who}"

    def _recent(self, key: str, window: int, now: float) -> deque[float]:
        hits = self._hits.get(key)
        if hits is None:
            return deque()
        while hits and hits[0] <= now - window:
            hits.popleft()
        return hits

    def retry_after(self, rule: Rule, who: str) -> int:
        """Secondes à attendre avant le prochain essai (0 : autorisé). N'enregistre rien."""
        now = time.monotonic()
        with self._lock:
            hits = self._recent(self._key(rule, who), rule.window, now)
            if len(hits) < rule.limit:
                return 0
            return max(1, math.ceil(hits[0] + rule.window - now))

    def add(self, rule: Rule, who: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) >= self.MAX_KEYS:
                self._sweep(now)
            key = self._key(rule, who)
            hits = self._recent(key, rule.window, now)
            hits.append(now)
            self._hits[key] = hits

    def hit(self, rule: Rule, who: str) -> int:
        """Compte un essai s'il est autorisé ; renvoie sinon le délai d'attente (sans le compter)."""
        wait = self.retry_after(rule, who)
        if not wait:
            self.add(rule, who)
        return wait

    def _sweep(self, now: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - DAY]:
            del self._hits[key]
        if len(self._hits) >= self.MAX_KEYS:  # attaque massive : on repart de zéro plutôt que saturer
            self._hits.clear()

    def clear(self, rule: Rule, who: str) -> None:
        """Efface un compteur (ex. délai entre deux télégrammes, levé dès que le code reçu a été validé)."""
        with self._lock:
            self._hits.pop(self._key(rule, who), None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def _wait_text(seconds: int) -> str:
    return f"{seconds} s" if seconds < 120 else f"{(seconds + 59) // 60} min"


def too_many(wait: int, message: str = "trop de tentatives") -> HTTPException:
    return HTTPException(429, f"{message}, réessayez dans {_wait_text(wait)}.",
                         headers={"Retry-After": str(wait)})


def enforce(rule: Rule, who: str, message: str = "trop de tentatives") -> None:
    """Compte l'essai, ou lève une 429 (avec l'en-tête Retry-After) si le plafond est atteint."""
    wait = limiter.hit(rule, who)
    if wait:
        raise too_many(wait, message)


def ensure_allowed(rule: Rule, who: str, message: str = "trop de tentatives") -> None:
    """Lève une 429 si le plafond est atteint, sans compter l'essai (pour les règles « échecs seulement »)."""
    wait = limiter.retry_after(rule, who)
    if wait:
        raise too_many(wait, message)


def mail_cooldown() -> Rule:
    """Délai entre deux télégrammes vers une même adresse (OTP_RESEND_COOLDOWN, 30 s par défaut)."""
    return Rule("mail-cooldown", 1, get_settings().otp_resend_cooldown)


async def api_rate_limit_middleware(request: Request, call_next):
    """Plafond général par IP sur /api : borne aussi la croissance des tables écrites à chaque requête
    (access_logs). Les WebSocket ne passent pas par ici (ils ont leurs propres limites)."""
    if request.url.path.startswith("/api"):
        wait = limiter.hit(API_IP, client_ip(request))
        if wait:
            return error_response(429, f"trop de requêtes, réessayez dans {_wait_text(wait)}.",
                                  {"Retry-After": str(wait)})
    return await call_next(request)


def client_ip(request: Request) -> str:
    """Adresse IP réelle du client.

    Derrière le proxy de Vite (même machine), toutes les requêtes arrivent de 127.0.0.1 : on lit alors
    X-Forwarded-For. Seule la DERNIÈRE adresse est fiable : notre proxy (vite.config.js) remplace l'en-tête
    par l'adresse réelle, et un proxy qui le complète l'ajoute à la fin ; ce qui précède peut être inventé.
    Un client qui n'est pas un proxy de confiance ne peut pas choisir son adresse : son en-tête est ignoré.

    Attention : uvicorn lit déjà X-Forwarded-For venant de 127.0.0.1 (option proxy-headers, active par
    défaut) et en déduit request.client. C'est pourquoi le proxy de Vite REMPLACE l'en-tête au lieu de le
    compléter : uvicorn ne voit alors qu'une adresse, la vraie."""
    host = request.client.host if request.client else "?"
    if host in get_settings().trusted_proxies_set:
        forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if forwarded:
            host = forwarded[-1]
    return host.removeprefix("::ffff:")[:45]  # IPv4 vue par un socket IPv6 : ::ffff:10.0.0.5 → 10.0.0.5
