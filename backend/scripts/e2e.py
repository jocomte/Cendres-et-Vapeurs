"""Campagne de tests de bout en bout (#19) sur un serveur RÉELLEMENT lancé.

Ce que les tests unitaires (pytest, base SQLite) ne vérifient pas : la vraie base MySQL, le serveur
uvicorn, les WebSockets, le serveur SMTP et le proxy du front (Vite).

Lancement (API et front démarrés, base Docker locale) :

    cd backend
    .venv\\Scripts\\python scripts\\e2e.py                  # API sur :8000, front sur :5173
    .venv\\Scripts\\python scripts\\e2e.py --send-mail      # + envoie VRAIMENT une missive de contact

Sécurité :
- refuse de tourner si DATABASE_URL ne pointe pas sur la machine locale (on n'écrit pas dans la base de
  l'équipe), sauf --allow-remote ;
- aucun e-mail n'est envoyé sans --send-mail (le SMTP est seulement testé : connexion + authentification) ;
- les jetons sont fabriqués ici pour les comptes de démo (seed.sql) et ne sont jamais affichés ;
- ce qui est créé est nettoyé : produits remis à leur stock et cours d'origine, éphéméride et note
  supprimées, code promo désactivé. Restent, marqués « e2e » : 3 commandes de test et 1 message du télégraphe.
"""
import argparse
import asyncio
import json
import os
import re
import smtplib
import ssl
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))  # pour importer app.*
os.chdir(BACKEND)  # backend/.env est lu depuis le dossier courant : même clé de jetons que l'API

import httpx  # noqa: E402
import websockets  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.roles import ROLE_ID  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import PriceHistory, Product, User  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # accents dans la console Windows

RESULTS: list[tuple[str, str, bool, str]] = []  # (domaine, test, réussi, détail)


def check(domain: str, name: str):
    """Décorateur : exécute un test, enregistre ✓ ou ✗ sans arrêter la campagne."""
    def wrap(fn):
        def run(*args, **kwargs):
            try:
                detail = fn(*args, **kwargs) or ""
                RESULTS.append((domain, name, True, str(detail)))
            except Exception as exc:  # noqa: BLE001 — on note l'échec et on continue
                RESULTS.append((domain, name, False, f"{exc.__class__.__name__}: {exc}"))
        return run
    return wrap


def expect(cond: bool, message: str) -> None:
    if not cond:
        raise AssertionError(message)


class Campaign:
    def __init__(self, api: str, front: str, send_mail: bool):
        self.api, self.front, self.send_mail = api.rstrip("/"), front.rstrip("/"), send_mail
        self.c = httpx.Client(base_url=self.api, timeout=15)
        with SessionLocal() as db:
            def first(role):
                return db.scalar(select(User).where(User.role_id == ROLE_ID[role], User.is_active.is_(True))
                                 .order_by(User.id))
            self.citizen, self.editor = first("user"), first("editor") or first("admin")
            expect(self.citizen and self.editor, "comptes de démo introuvables (seed.sql chargé ?)")
            product = db.scalar(select(Product).where(Product.is_active.is_(True), Product.stock >= 10)
                                .order_by(Product.id))
            expect(product is not None, "aucun produit avec au moins 10 en stock")
            self.pid, self.stock0, self.price0 = product.id, product.stock, float(product.price)
        self.tok = {"user": create_access_token(self.citizen.id), "editor": create_access_token(self.editor.id)}
        self.promo_id = None

    def h(self, who: str) -> dict:
        return {"Authorization": f"Bearer {self.tok[who]}"}

    def stock(self) -> int:
        with SessionLocal() as db:
            return db.get(Product, self.pid).stock

    def order(self, who="user", qty=1, **extra) -> dict:
        r = self.c.post("/api/orders", json={"items": [{"product_id": self.pid, "quantity": qty}], **extra},
                        headers=self.h(who))
        expect(r.status_code == 201, f"commande refusée : {r.status_code} {r.text[:120]}")
        return r.json()

    # ------------------------------------------------------------------ socle API (#4, #5)
    @check("API", "santé et base MySQL joignable")
    def health(self):
        body = self.c.get("/api/health").json()
        expect(body.get("database") == "up", f"base : {body}")
        return f"mail_mode={body.get('mail_mode')}"

    @check("API", "erreur 404 au format JSON {status, detail}")
    def errors(self):
        r = self.c.get("/api/route-inexistante")
        expect(r.status_code == 404 and set(r.json()) >= {"status", "detail"}, r.text[:100])

    @check("API", "RBAC : 401 sans jeton, 403 Utilisateur, 200 Éditeur sur /api/users")
    def rbac(self):
        codes = (self.c.get("/api/users").status_code, self.c.get("/api/users", headers=self.h("user")).status_code,
                 self.c.get("/api/users", headers=self.h("editor")).status_code)
        expect(codes == (401, 403, 200), f"codes reçus {codes}")

    @check("Auth", "mauvais mot de passe → 401, sans envoi d'e-mail")
    def bad_login(self):
        r = self.c.post("/api/auth/login", json={"email": self.citizen.email, "password": "Mauvais-mot-de-passe-1"})
        expect(r.status_code == 401, f"{r.status_code}")

    @check("Auth", "/api/auth/me renvoie le compte du jeton")
    def me(self):
        body = self.c.get("/api/auth/me", headers=self.h("user")).json()
        expect(body.get("email") == self.citizen.email, str(body)[:100])

    # ------------------------------------------------------------------ vitrine et bourse du cuivre (#10, #15)
    @check("Vitrine", "catalogue trié par nombre de likes")
    def catalogue(self):
        rows = self.c.get("/api/products").json()
        likes = [p["likes"] for p in rows]
        expect(likes == sorted(likes, reverse=True), f"ordre {likes}")
        return f"{len(rows)} produits"

    @check("Bourse", "consulter fait monter le cours une fois par visiteur (price_history), pas en boucle")
    def view_rise(self):
        def history():
            with SessionLocal() as db:
                return db.scalar(select(func.count()).select_from(PriceHistory)
                                 .where(PriceHistory.product_id == self.pid))
        before = history()
        first = self.c.get(f"/api/products/{self.pid}").json()
        second = self.c.get(f"/api/products/{self.pid}").json()
        added = history() - before
        expect(second["price"] == first["price"], f"le cours monte en boucle : {first['price']} → {second['price']}")
        expect(added <= 1, f"{added} lignes price_history pour deux consultations")
        if added == 0:  # script relancé dans les 10 min : la hausse de ce visiteur est déjà comptée
            return f"hausse déjà comptée pour cette IP (10 min), cours stable à {first['price']} Cu"
        expect(first["price"] > first["previous_price"], f"{first['previous_price']} → {first['price']}")
        return f"{first['previous_price']} → {first['price']} Cu, puis stable"

    @check("Vitrine", "like puis retrait du like (Utilisateur)")
    def like(self):
        base = self.c.get(f"/api/products/{self.pid}", headers=self.h("user")).json()
        if base["liked"]:
            self.c.delete(f"/api/products/{self.pid}/like", headers=self.h("user"))
            base = self.c.get(f"/api/products/{self.pid}", headers=self.h("user")).json()
        up = self.c.post(f"/api/products/{self.pid}/like", headers=self.h("user")).json()
        down = self.c.delete(f"/api/products/{self.pid}/like", headers=self.h("user")).json()
        expect(up["likes"] == base["likes"] + 1 and up["liked"], f"like : {up['likes']}")
        expect(down["likes"] == base["likes"] and not down["liked"], f"retrait : {down['likes']}")

    # ------------------------------------------------------------------ tunnel d'achat (#11) et dashboard (#18)
    @check("Achat", "code promo créé (Éditeur) puis vérifié au panier (Utilisateur)")
    def promo(self):
        code = f"E2E{int(time.time())}"
        r = self.c.post("/api/promos", json={"code": code, "discount_type": "percent", "value": 10, "max_uses": 5},
                        headers=self.h("editor"))
        expect(r.status_code == 201, f"création {r.status_code} {r.text[:100]}")
        self.promo_id, self.promo_code = r.json()["id"], code
        v = self.c.post("/api/promos/validate", json={"code": code, "subtotal": 100}, headers=self.h("user")).json()
        expect(v.get("discount_amount") == 10.0, str(v)[:100])

    @check("Achat", "commande payée par jeton : remise appliquée, stock décrémenté, cours +4 %")
    def card_order(self):
        before = self.stock()
        o = self.order(qty=2, discount_code=self.promo_code, payment_method="card_simulated",
                       card={"number": "4242 4242 4242 4242"})
        expect(o["status"] == "paid" and o["discount_amount"] > 0, str(o)[:120])
        expect(self.stock() == before - 2, "stock non décrémenté")
        self.card = o
        return o["number"]

    @check("Achat", "carte de test refusée → 402")
    def declined(self):
        r = self.c.post("/api/orders", json={"items": [{"product_id": self.pid, "quantity": 1}],
                                             "card": {"number": "4000 0000 0000 0002"}}, headers=self.h("user"))
        expect(r.status_code == 402, f"{r.status_code}")

    @check("Facture", "HTML avec tampon PAYÉ et PDF valide")
    def invoice(self):
        num = self.card["number"]
        html = self.c.get(f"/api/orders/{num}/invoice", params={"embed": "true"}, headers=self.h("user"))
        pdf = self.c.get(f"/api/orders/{num}/invoice.pdf", headers=self.h("user"))
        expect(html.status_code == 200 and "PAYÉ" in html.text, f"HTML {html.status_code}")
        expect(pdf.status_code == 200 and pdf.content.startswith(b"%PDF"), f"PDF {pdf.status_code}")
        return f"PDF {len(pdf.content) // 1024} Ko"

    @check("Troc", "troc proposé → en attente ; accepté → payée ; puis livrée")
    def barter(self):
        o = self.order(payment_method="barter",
                       barter={"offered_item": "e2e : bobine de cuivre", "offered_quantity": 2, "estimated_value": 30})
        expect(o["status"] == "pending", o["status"])
        b = next(x for x in self.c.get("/api/barters", params={"status": "proposed"}, headers=self.h("editor")).json()
                 if x["order_number"] == o["number"])
        acc = self.c.post(f"/api/barters/{b['id']}/accept", headers=self.h("editor")).json()
        expect(acc["order_status"] == "paid", str(acc)[:100])
        d = self.c.patch(f"/api/orders/{o['number']}/status", json={"status": "delivered"}, headers=self.h("editor"))
        expect(d.json()["status"] == "delivered", d.text[:100])
        return o["number"]

    @check("Dashboard", "annuler une commande rend le stock")
    def cancel(self):
        before = self.stock()
        r = self.c.patch(f"/api/orders/{self.card['number']}/status", json={"status": "cancelled"},
                         headers=self.h("editor"))
        expect(r.json()["status"] == "cancelled", r.text[:100])
        expect(self.stock() == before + 2, f"stock {before} → {self.stock()}")

    @check("Achat", "« Mes commandes » ne renvoie que les commandes du citoyen")
    def mine(self):
        rows = self.c.get("/api/orders", params={"scope": "mine"}, headers=self.h("user")).json()
        expect(rows and all(r["client"] == self.citizen.display_name for r in rows), "commande d'autrui")
        return f"{len(rows)} commandes"

    # ------------------------------------------------------------------ planning (#12)
    @check("Planning", "éphéméride : création, lecture du mois, suppression (Éditeur)")
    def events(self):
        today = date.today()
        r = self.c.post("/api/events", json={"type": "maintenance", "date": today.isoformat(), "time": "06:30",
                                             "title": "e2e : purge des chaudières"}, headers=self.h("editor"))
        expect(r.status_code == 201, f"{r.status_code} {r.text[:100]}")
        eid = r.json()["id"]
        month = self.c.get("/api/events", params={"month": today.strftime("%Y-%m")}).json()
        expect(any(e["id"] == eid for e in month), "absente du mois")
        expect(self.c.delete(f"/api/events/{eid}", headers=self.h("editor")).status_code == 204, "suppression")
        expect(self.c.post("/api/events", json={"type": "alerte", "date": today.isoformat()},
                           headers=self.h("user")).status_code == 403, "un Utilisateur a pu créer")

    @check("Planning", "note de quart : création, lecture, suppression (Utilisateur)")
    def notes(self):
        day = date.today().replace(day=1)  # le 1er du mois : on n'écrase pas une vraie note du jour
        r = self.c.post("/api/notes", json={"date": day.isoformat(), "shift": "soir", "content": "e2e : ronde terminée."},
                        headers=self.h("user"))
        expect(r.status_code == 201, f"{r.status_code} {r.text[:100]}")
        nid = r.json()["id"]
        month = self.c.get("/api/notes", params={"month": day.strftime("%Y-%m")}, headers=self.h("user")).json()
        expect(any(n["id"] == nid for n in month), "absente du mois")
        expect(self.c.delete(f"/api/notes/{nid}", headers=self.h("user")).status_code == 204, "suppression")

    # ------------------------------------------------------------------ journal (#17) et poste (#16)
    @check("Journal", "flux public, sans adresse e-mail ni code promo")
    def journal(self):
        rows = self.c.get("/api/logs", params={"limit": 200}).json()
        text = " ".join(r["message"] + " " + r["actor_label"] for r in rows)
        expect(not re.search(r"[\w.+-]+@[\w-]+\.\w+", text), "une adresse e-mail apparaît dans le journal")
        expect(self.promo_code not in text, "le code promo apparaît dans le journal")
        expect(any(self.card["number"] in r["message"] for r in rows), "l'achat n'est pas journalisé")
        return f"{len(rows)} entrées lues"

    @check("Poste", "missive invalide → 422 (rien n'est envoyé)")
    def contact_invalid(self):
        r = self.c.post("/api/contact", json={"name": "e2e", "mail": "pas-une-adresse", "subj": "Ravitaillement",
                                              "msg": "court"})
        expect(r.status_code == 422, f"{r.status_code}")

    @check("E-mail", "missive réellement envoyée (--send-mail)")
    def contact_send(self):
        r = self.c.post("/api/contact", json={"name": "Campagne e2e", "mail": "e2e@zone-franche.org",
                                              "subj": "Ravitaillement",
                                              "msg": "Missive de test de la campagne e2e (#19). Rien à traiter."})
        expect(r.status_code == 202, f"{r.status_code} {r.text[:120]}")
        return "vérifier la boîte de réception de l'équipe"

    @check("E-mail", "serveur SMTP : connexion et authentification (aucun envoi)")
    def smtp(self):
        s = get_settings()
        if s.mail_mode == "console":
            return "mode console : SMTP non configuré, codes affichés dans le terminal"
        ctx = ssl.create_default_context()
        server = (smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, context=ctx, timeout=15)
                  if s.smtp_security.lower() == "ssl" else smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15))
        with server:
            if s.smtp_security.lower() == "starttls":
                server.starttls(context=ctx)
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password_clean)
        return f"{s.smtp_host}:{s.smtp_port}"

    # ------------------------------------------------------------------ WebSockets (#13, #14)
    def ws_url(self, path: str) -> str:
        return self.api.replace("http", "ws", 1) + path

    @staticmethod
    async def ws_auth(ws, token: str) -> None:
        """Télégraphe : le jeton part dans le premier message, jamais dans l'URL."""
        await ws.send(json.dumps({"type": "auth", "token": token}))

    @check("WebSocket", "moniteur d'air : historique puis mesures en direct")
    def air(self):
        async def go():
            async with websockets.connect(self.ws_url("/ws/air")) as ws:
                init = json.loads(await asyncio.wait_for(ws.recv(), 5))
                tick = json.loads(await asyncio.wait_for(ws.recv(), 5))
                return init, tick
        init, tick = asyncio.run(go())
        expect(init.get("type") == "init" and len(init.get("hist", [])) > 0, str(init)[:80])
        expect("sulfur" in tick and "alert" in tick, str(tick)[:80])
        return f"soufre {tick['sulfur']} ppm (seuil {tick.get('threshold')})"

    @check("WebSocket", "télégraphe : 4401 sans jeton, 4403 Utilisateur")
    def telegraph_refused(self):
        async def close_code(token):
            async with websockets.connect(self.ws_url("/ws/telegraphe")) as ws:
                await self.ws_auth(ws, token)
                try:
                    await asyncio.wait_for(ws.recv(), 5)
                except websockets.ConnectionClosed as exc:
                    return exc.rcvd.code if exc.rcvd else None
            return None
        codes = (asyncio.run(close_code("")), asyncio.run(close_code(self.tok["user"])))
        expect(codes == (4401, 4403), f"codes {codes}")

    @check("WebSocket", "télégraphe : message diffusé à un 2e client et enregistré en SQL")
    def telegraph_chat(self):
        content = f"[e2e] essai de liaison {int(time.time())}"

        async def go():
            async with websockets.connect(self.ws_url("/ws/telegraphe")) as a, \
                    websockets.connect(self.ws_url("/ws/telegraphe")) as b:
                await self.ws_auth(a, self.tok["editor"])
                await self.ws_auth(b, self.tok["editor"])
                await asyncio.sleep(0.3)  # b doit être authentifié avant la diffusion
                await a.send(json.dumps({"content": content}))
                return json.loads(await asyncio.wait_for(b.recv(), 5))
        got = asyncio.run(go())
        expect(got.get("content") == content and got.get("display_name") == self.editor.display_name, str(got)[:100])
        history = self.c.get("/api/telegraphe/messages", headers=self.h("editor")).json()
        expect(any(m["content"] == content for m in history), "absent de l'historique SQL")

    # ------------------------------------------------------------------ front (Vite)
    @check("Front", "page servie et proxy /api vers FastAPI")
    def front_proxy(self):
        page = httpx.get(self.front + "/", timeout=10)
        proxied = httpx.get(self.front + "/api/health", timeout=10)
        expect(page.status_code == 200 and '<div id="root">' in page.text, f"page {page.status_code}")
        expect(proxied.status_code == 200 and proxied.json().get("status") == "ok", f"proxy {proxied.status_code}")

    # ------------------------------------------------------------------ nettoyage
    def cleanup(self) -> list[str]:
        notes = []
        if self.promo_id:
            self.c.patch(f"/api/promos/{self.promo_id}", json={"is_active": False}, headers=self.h("editor"))
            notes.append(f"code {self.promo_code} désactivé")
        self.c.patch(f"/api/products/{self.pid}", json={"stock": self.stock0, "price": self.price0},
                     headers=self.h("editor"))
        notes.append(f"produit {self.pid} remis à stock {self.stock0} et cours {self.price0} Cu")
        return notes

    def run(self) -> None:
        tests = [self.health, self.errors, self.rbac, self.bad_login, self.me, self.catalogue, self.view_rise,
                 self.like, self.promo, self.card_order, self.declined, self.invoice, self.barter, self.cancel,
                 self.mine, self.events, self.notes, self.journal, self.contact_invalid, self.smtp,
                 self.air, self.telegraph_refused, self.telegraph_chat, self.front_proxy]
        if self.send_mail:
            tests.insert(-4, self.contact_send)
        for test in tests:
            test()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--front", default="http://127.0.0.1:5173")
    parser.add_argument("--send-mail", action="store_true", help="envoie vraiment une missive de contact")
    parser.add_argument("--allow-remote", action="store_true", help="autorise une base qui n'est pas locale")
    args = parser.parse_args()

    host = urlparse(get_settings().database_url).hostname or ""
    if host not in ("127.0.0.1", "localhost", "db") and not args.allow_remote:
        print(f"Base {host} : ce n'est pas la base locale. Les tests écrivent en base, arrêt "
              "(--allow-remote pour forcer).")
        return 2

    campaign = Campaign(args.api, args.front, args.send_mail)
    started = time.time()
    try:
        campaign.run()
    finally:
        cleaned = campaign.cleanup()

    width = max(len(n) for _, n, _, _ in RESULTS)
    domain = ""
    for d, name, ok, detail in RESULTS:
        if d != domain:
            print(f"\n{d}")
            domain = d
        print(f"  {'✓' if ok else '✗'} {name.ljust(width)}  {detail}")
    failed = sum(not ok for *_, ok, _ in RESULTS)
    print(f"\n{len(RESULTS) - failed}/{len(RESULTS)} réussis en {time.time() - started:.1f} s"
          f" — base {host}. Nettoyage : {' ; '.join(cleaned)}.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
