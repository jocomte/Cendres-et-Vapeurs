# Cendres & Vapeur — API

API FastAPI branchée sur la base **MySQL** de l'équipe (`database/mysql/schema.sql`) et
compatible avec le **front React** de la branche `mamadou` (mêmes routes et mêmes noms de champs :
`src/services/*.js` et `mappers.js` fonctionnent sans modification).

## D'où vient ce backend
C'est la **fusion des deux backends de l'équipe**, en gardant les points forts de chacun :

| Partie | Origine | Pourquoi |
|---|---|---|
| Architecture (`app/core`, `app/models`, SQLAlchemy 2, pydantic-settings, Alembic, pytest) | `ilija` | code structuré, testable sans MySQL |
| Erreurs `{status, detail}`, RBAC relu en base à chaque requête, codes 2FA hachés **en base** | `ilija` | survivent à un redémarrage, plusieurs workers possibles |
| Panier serveur, paiement simulé (Luhn, carte refusée), troc, facture **PDF** | `ilija` | |
| Contrat du front (noms de champs, routes), récupération de compte, gestion des rôles | `mamad` | le front React l'utilise déjà |
| Bourse du cuivre (consultation +1 à 4 %, achat +4 %, dérive vers le cours de base) | `mamad` | consigne du sujet |
| Télégraphe et moniteur d'air (WebSocket), bureau de poste, journal des survivants, facture HTML au style du site | `mamad` | |
| Écriture du planning (éphémérides et notes : création, modification, suppression) | `planning` | |
| Journal d'accès `access_logs` (#6), création et retrait de produits (#18) | nouveau | manquaient dans les deux |

Quand les deux versions ne concordaient pas, voici ce qui a été retenu :
- **Jeton JWT** : `sub` = id utilisateur (Ilija). Le front ne lit que `exp`, donc rien ne change pour lui.
- **Commandes** : la réponse contient les champs des deux (`items` = nombre d'articles comme chez mamad,
  `lines` = détail des lignes). Le code promo s'envoie en `discount_code` (front) ou `code`.
- **Qui voit toutes les commandes** : éditeurs et administrateurs (mamad, pour le dashboard) ;
  un utilisateur ne voit que les siennes.
- **Factures** : `{ref}` = numéro `FAC-…` (front) ou id ; jeton dans l'en-tête `Authorization` uniquement.
- **Planning** : réponses au format de mamad (`event_type`, `event_date`, `note_date`…), lues par le front ;
  en entrée, les noms de la branche planning (`type`, `date`, `time`) sont aussi acceptés.
- **Codes 2FA** : un code de connexion ne peut pas servir à réinitialiser un mot de passe, et inversement.

## Démarrage
```bash
# 1. Base MySQL (à la racine du projet) : schéma + données de démo chargés au 1er lancement
#    Mots de passe obligatoires dans le .env à la racine (modèle : .env.example)
docker compose up -d          # MySQL sur 127.0.0.1:3307, phpMyAdmin sur http://localhost:8090

# 2. API (dans backend/)
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # Windows : copy .env.example .env
python scripts/ensure_secret.py .env          # SECRET_KEY aléatoire (start-server.bat le fait tout seul)
uvicorn app.main:app --reload --port 8000     # ou : start-server.bat (Windows)
```
- `SECRET_KEY` est obligatoire : l'API refuse de démarrer avec une clé vide, publique (`change-me`…) ou de
  moins de 32 caractères, **dans tous les environnements**. Avec une clé connue, n'importe qui signerait
  lui-même un jeton administrateur.
- Santé : http://localhost:8000/health (ou `/api/health`). Swagger (http://localhost:8000/docs) est **fermé par
  défaut** : `DOCS_ENABLED=true` dans `backend/.env` pour l'ouvrir pendant le développement (laissez-le fermé en démo).
- Front React : `VITE_USE_MOCK=false` dans son `.env` ; le proxy Vite envoie `/api` et `/ws` vers le port 8000.

Sans `SMTP_USER` dans `.env`, aucun e-mail n'est envoyé : **le code 2FA s'affiche dans le terminal
d'uvicorn** (mode `console`). Pour de vrais e-mails Gmail : mot de passe d'application dans `SMTP_PASSWORD`.

`ADMIN_EMAIL` / `ADMIN_PASSWORD` (facultatifs) : ce compte est créé ou promu administrateur au démarrage.

## Schéma et migrations
Le schéma de référence est `database/mysql/schema.sql` (tables, contraintes, triggers, procédure
`enforce_min_role`). Les modèles SQLAlchemy de `app/models/` en sont le miroir exact.
Alembic part d'une révision « baseline » vide :
```bash
alembic stamp head                                  # une fois, sur une base créée par docker
alembic revision --autogenerate -m "description"    # pour les évolutions suivantes
```

## Authentification (contrat partagé avec le front)
| Endpoint | Corps | Réponse |
|---|---|---|
| `POST /api/auth/register` | `{name, email, password}` | 202 `{sent, expires_in, mode}` — même réponse si l'adresse a déjà un compte (aucun code ne part alors), 422 mot de passe faible ou nom réservé |
| `POST /api/auth/login` | `{email, password}` | 202 `{sent, expires_in, mode}` — 401 identique que l'adresse existe ou non |
| `POST /api/auth/resend` | `{email}` | 202 — même réponse sans demande en cours (rien ne part), 429 moins de 30 s depuis le dernier envoi |
| `POST /api/auth/verify-2fa` | `{email, code}` | 200 `{token, role, name}` — 401 code faux/expiré, 429 après 5 essais |
| `GET /api/auth/me` | jeton `Bearer` | profil du citoyen connecté |
| `POST /api/auth/logout` | jeton `Bearer` | 200 `{ok}` — ce jeton est refusé ensuite (401), même s'il a été copié |
| `POST /api/auth/login-code` | `{email}` | 202 — connexion sans mot de passe, le code se valide sur `/verify-2fa` |
| `POST /api/auth/forgot-password` | `{email}` | 202 — code de réinitialisation (même réponse si l'adresse est inconnue) |
| `POST /api/auth/reset-password` | `{email, code, password}` | 200 `{ok}` — 401 code faux, 422 mot de passe faible |

- Mots de passe : 8 caractères min., une lettre et un chiffre. Nouveaux comptes hachés en
  `scrypt$sel$empreinte` (même format que `server/users.py`) ; les comptes du seed (bcrypt) sont acceptés.
- Codes 2FA : 6 chiffres tirés avec `secrets`, stockés **hachés** (HMAC-SHA256) dans `two_factor_sessions`,
  valables 5 min, 5 essais, un seul code valable à la fois, consommé à l'usage.
- **Inscription prouvée par e-mail** : le compte est créé inactif (`is_active = FALSE`) et ne s'active qu'avec le
  code reçu (`/verify-2fa`). Tant qu'il est en attente, il ne permet ni connexion, ni code, ni réinitialisation.
  Une nouvelle inscription sur une adresse jamais confirmée **reprend** le compte en attente : inscrire l'adresse
  de quelqu'un d'autre ne la bloque plus. Et `/register` ne révèle plus quelles adresses ont un compte.
- **Rien ne trahit l'existence d'un compte**, ni la réponse, ni son délai, ni les refus :
  - les limites par adresse (30 s entre deux télégrammes, 6 par heure) comptent toute adresse, inscrite ou non ;
  - `/register`, `/resend`, `/login-code` et `/forgot-password` répondent tout de suite ; le compte, le code et
    l'e-mail sont traités **après** la réponse (un échec SMTP est journalisé côté serveur, le code retiré) ;
  - `/login` vérifie un mot de passe factice quand l'adresse est inconnue : même temps de calcul.
- **Noms réservés** : « Moniteur », « Bureau de poste », « Administrateur »… et tout nom contenant « alerte »
  ou « moniteur » sont refusés à l'inscription : personne ne signe de fausse alerte dans le journal.
- Jeton JWT (HS256, 2 h) : `sub` = id utilisateur. Le rôle et le nom qu'il contient sont informatifs :
  **le rôle est relu en base à chaque requête**.
- **Jetons révocables** ([`app/core/security.py`](app/core/security.py)) :
  - chaque jeton porte une empreinte du mot de passe (`pwd`, HMAC avec `SECRET_KEY`) : **changer de mot de
    passe ferme toutes les sessions ouvertes**, y compris un jeton volé ;
  - `POST /api/auth/logout` met l'identifiant du jeton (`jti`) sur liste noire jusqu'à son expiration. Cette
    liste est en mémoire : un redémarrage d'uvicorn l'efface (le jeton expire de toute façon sous 2 h).
  - Un jeton émis avant cette version (sans `pwd` ni `jti`) est refusé : chacun se reconnecte une fois.

## Tests
```bash
pytest
```
Les tests utilisent une base SQLite en mémoire et capturent les e-mails : ni MySQL ni SMTP requis.

### Tests de bout en bout (serveur lancé)
Avec l'API (`:8000`), le front (`:5173`) et la base MySQL Docker **locale** démarrés :
```bash
.venv\Scripts\python scripts\e2e.py               # 24 vérifications, environ 3 s
.venv\Scripts\python scripts\e2e.py --send-mail   # + envoie vraiment une missive de contact
```
Le script parcourt l'API (RBAC, vitrine, bourse du cuivre, achat, facture, troc, dashboard, planning,
journal, poste), les WebSockets (moniteur d'air, télégraphe), le serveur SMTP (connexion seulement)
et le proxy du front. Il refuse de tourner sur une base distante (`--allow-remote` pour forcer)
et remet le produit testé à son stock et à son cours d'origine.

## Limitation des essais

Compteurs en mémoire ([`app/core/ratelimit.py`](app/core/ratelimit.py)), à fenêtre glissante. Au-delà du
plafond : **429** avec l'en-tête `Retry-After` (secondes) et un message lisible.

| Règle | Plafond | Contre |
|---|---|---|
| Mots de passe erronés, par compte | 5 / 15 min, puis blocage même avec le bon | force brute ciblée |
| Essais de connexion, par IP | 30 / 10 min | force brute sur plusieurs comptes |
| Codes 2FA erronés, par compte (tous codes confondus) | 10 / 15 min | redemander un code toutes les 30 s |
| Codes essayés, par IP (`verify-2fa`, `reset-password`) | 30 / 10 min | |
| E-mails envoyés à une même adresse | 6 / heure | bombardement d'une boîte |
| Demandes d'e-mail, par IP (même vers une adresse inconnue) | 20 / heure | |
| E-mails envoyés au total (2FA + contact) | 300 / jour | épuisement du quota Gmail (≈ 500/jour) |
| Inscriptions valables, par IP | 5 / heure | création de comptes en masse |
| Codes promo essayés, par compte (`/promos/validate`, `/cart/discount`, paiement) | 20 / 10 min | devinette des codes |
| Commandes validées, par compte | 10 / heure | boutique vidée (le paiement est simulé) |
| Toutes les requêtes `/api`, par IP | 240 / min (le front en fait ~45) | base remplie par `access_logs` |
| Fiches produit, par IP | 120 / min | |
| Hausse du cours à la consultation | 1 par IP et par produit / 10 min | emballement de la bourse du cuivre |
| Messages du télégraphe, par compte | 30 / min | inondation du chat |
| Éruptions et ventilations (`/api/air/…`), par compte | 6 / 10 min | journal rempli en boucle |

L'adresse IP est lue dans `X-Forwarded-For` **seulement** quand la requête vient d'un proxy de confiance
(`TRUSTED_PROXIES`, par défaut `127.0.0.1,::1` : le proxy de Vite) ; on prend la dernière adresse, celle
qu'ajoute le proxy. Un client direct ne peut donc pas choisir son IP. Les compteurs repartent de zéro au
redémarrage d'uvicorn et ne sont pas partagés entre plusieurs processus.

## Autres protections

- **Bourse du cuivre** : la hausse automatique (consultation, achat) ne dépasse jamais **3 fois le cours de
  base**. Un éditeur peut toujours fixer un cours plus haut à la main (`PATCH /api/products/{id}`).
- **Stock** : le paiement étant simulé, acheter ne coûte rien. Une commande contient au plus **30 articles**,
  et un compte au plus **60 articles sur 24 h** (commandes payées, livrées ou en troc ; une annulation les rend).
  Un compte ne peut plus vider la boutique.
- **Troc** : au plus **2 trocs en attente** par compte (409 au-delà) et **20 articles** par commande payée en troc
  (422). Un troc sans réponse depuis **48 h** est refusé d'office : commande annulée, stock et code promo rendus
  (vérifié au plus une fois par minute, à la lecture du catalogue, au paiement et à chaque `GET /api/barters`).
- **Aucun jeton dans une URL** : une URL finit dans le journal d'uvicorn, les proxys et l'historique du navigateur.
  Les factures exigent l'en-tête `Authorization` ; le télégraphe reçoit le jeton dans son **premier message**.
- **En-têtes de sécurité** sur toutes les réponses ([`app/core/headers.py`](app/core/headers.py)) :
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, une CSP sans aucun script
  (`default-src 'none'`, `frame-ancestors 'none'`), `Referrer-Policy: no-referrer`, et `Cache-Control: no-store`
  sur `/api`. Le front (Vite) envoie lui aussi `X-Frame-Options: DENY` et `frame-ancestors 'none'` :
  aucun site ne peut afficher le dashboard dans un cadre invisible (clickjacking).
- **Documentation interactive** (`/docs`, `/redoc`, `/openapi.json`) fermée par défaut (`DOCS_ENABLED`).
- **Journal non usurpable** : le nom saisi dans le formulaire de contact n'est jamais affiché comme auteur.
  L'entrée est signée « Bureau de poste » et cite le nom, sur une ligne, marqué « nom non vérifié ».
- **Moniteur d'air** : au plus 200 écrans branchés en même temps sur `/ws/air` (fermeture 1013 au-delà).
- **Journal** : un vote ne s'y inscrit qu'une fois par jour (retirer / remettre son vote en boucle n'y écrit plus).
  `access_logs` n'enregistre pas les lectures que le front répète toutes les 4 s (`GET /api/logs`, `/api/products`).
- **Dépendances figées** : `requirements.txt` fixe chaque version (`==`), testée ; `package-lock.json` fait de
  même pour le front.

## HTTP ou HTTPS

Tout passe en HTTP **en clair** : mots de passe, codes 2FA et jetons. C'est sans risque tant que le site et
l'API restent sur la machine qui les lance, ce qui est le réglage par défaut : uvicorn écoute sur
`127.0.0.1` (`start-server.bat`) et Vite sur `localhost`. **N'ouvrez pas** le site au réseau
(`npm run dev -- --host`, `uvicorn --host 0.0.0.0`) : un voisin du wifi lirait tout. Pour une démo sur
plusieurs PC, chacun lance le site chez lui et seule la base est partagée (voir le README racine). Une mise
en ligne réelle passerait derrière un proxy HTTPS (Caddy, nginx + Let's Encrypt).

## Format d'erreur (toutes les routes)
`{"status": 404, "detail": "Ressource introuvable."}` — `detail` est toujours une chaîne, affichée telle
quelle par le front (`src/services/api.js`).

## Contrôle d'accès (RBAC)
Quatre niveaux, ceux de la table `roles` : Invité 0 < Utilisateur 1 < Éditeur 2 < Administrateur 3.
Chaque route déclare son rôle minimal :

```python
from app.core.deps import require_role
from app.core.roles import Role

@router.post("/api/products", status_code=201)
def create_product(data: ProductIn, user = Depends(require_role(Role.EDITOR))):
    ...
```
- Pas de jeton sur une route protégée : **401**. Jeton valide mais rôle insuffisant : **403**.
- Un compte rétrogradé ou désactivé perd ses droits immédiatement.

### Qui peut quoi
| Rôle minimal | Actions |
|---|---|
| Invité | consulter produits, planning, notes, journal, moniteur ; envoyer le formulaire de contact |
| Utilisateur | aimer un produit, valider un code promo, commander, voir ses factures, écrire ses notes de quart, déclencher une éruption / ventiler |
| Éditeur | créer, modifier, retirer des produits ; planning ; télégraphe de l'ombre ; voir toutes les commandes et la liste des citoyens |
| Administrateur | changer les rôles ; modifier ou supprimer la note de n'importe qui |

## Vitrine, votes et bourse du cuivre (#10)
| Endpoint | Rôle | Réponse |
|---|---|---|
| `GET /api/products` | Invité | produits actifs triés par `likes` décroissants, avec `liked` (mon vote) ; l'offre fait dériver 2 cours au plus toutes les 4 s |
| `GET /api/products/{id}` | Invité | détail ; **la consultation fait monter le cours de 1 à 4 %** — 404 inconnu ou retiré |
| `POST /api/products/{id}/like` · `DELETE …/like` | Utilisateur | produit à jour (`likes`, `liked`) |
| `POST /api/products` | Éditeur | `{name, category, description?, base_price, stock?}` → 201 — 409 nom déjà pris |
| `PATCH /api/products/{id}` | Éditeur | `stock`, `price` (cours fixé à la main), `base_price`, `name`, `category`, `description` |
| `DELETE /api/products/{id}` | Éditeur | 204 — retiré de la vitrine (archivé : les factures passées restent intactes) |

Chaque variation volontaire du cours est inscrite dans `price_history` (`view`, `purchase`, `manual`, `init`).

## Panier, remises, commandes, factures (#11)
Tous les montants sont **recalculés côté serveur** ; le front n'envoie que ids, quantités et code.
| Endpoint | Corps | Réponse |
|---|---|---|
| `GET /api/cart` | | panier : `items`, `subtotal`, `discount`, `discount_amount`, `total` |
| `POST /api/cart/items` | `{product_id, quantity}` | 201 + panier (quantités additionnées) — 404 produit, 409 stock |
| `PATCH /api/cart/items/{product_id}` | `{quantity}` (0 = retire) | panier |
| `DELETE /api/cart/items/{product_id}` · `DELETE /api/cart` | | panier |
| `POST /api/promos/validate` | `{code, subtotal?}` | `{code, discount_type, value, discount_amount, total…}` sans rien consommer — 404 inconnu, 400 expiré/inactif/épuisé |
| `GET /api/promos` *(Éditeur+)* | | codes avec `used_count` et `state` (`active`, `inactive`, `upcoming`, `expired`, `exhausted`) |
| `POST /api/promos` *(Éditeur+)* | `{code, discount_type, value, valid_from?, valid_until?, max_uses?}` | 201 — 409 code déjà pris, 422 pourcentage > 100 ou dates inversées |
| `PATCH /api/promos/{id}` *(Éditeur+)* | champs facultatifs, dont `is_active` | code mis à jour |
| `DELETE /api/promos/{id}` *(Éditeur+)* | | 204 — 409 si le code figure sur une facture (le désactiver à la place) |
| `POST /api/cart/discount` · `DELETE /api/cart/discount` | `{code}` | panier avec remise |
| `POST /api/orders` | `{items?, discount_code?, payment_method?, card?, barter?}` | 201 commande : `number`, `client`, `items` (nb d'articles), `lines`, `subtotal`, `discount_code`, `discount_amount`, `total`, `status` — troc : 409 si déjà 2 trocs en attente, 422 au-delà de 20 articles |
| `GET /api/orders` | `?scope=mine\|all` | Utilisateur : ses commandes ; Éditeur+ : toutes par défaut |
| `GET /api/orders/{ref}` | | détail (client ou Éditeur+, sinon 404) |
| `GET /api/orders/{ref}/invoice` | `?embed=true` | facture **HTML** imprimable, au style du site (jeton en en-tête) |
| `GET /api/orders/{ref}/invoice.pdf` | | facture **PDF** (téléchargement, jeton en en-tête) |
| `PATCH /api/orders/{ref}/status` *(Éditeur+)* | `{status: delivered\|cancelled}` | payée → livrée / annulée, en attente → annulée ; l'annulation rend le stock et le code promo — 409 transition impossible |
| `GET /api/barters` *(Éditeur+)* | `?status=proposed\|accepted\|refused` | propositions de troc avec `client`, `order_number`, `order_total` |
| `POST /api/barters/{id}/accept` *(Éditeur+)* | | la commande passe en `paid` — 409 si déjà tranché |
| `POST /api/barters/{id}/refuse` *(Éditeur+)* | | la commande est annulée (stock et code rendus) |

- La commande est validée en **une transaction** : stock décrémenté, remise consommée, prix figés dans
  `order_items`, cours de chaque produit acheté +4 %. Un échec (stock pris entre-temps, code épuisé,
  paiement refusé) annule tout.
- Paiement simulé : aucune donnée de carte stockée. Sans `card`, accepté ; numéro invalide → 422 ;
  `4000 0000 0000 0002` → 402 (refus). `payment_method: "barter"` + `barter{offered_item,…}` → commande `pending`.

## Gestion des citoyens
| Endpoint | Rôle | Réponse |
|---|---|---|
| `GET /api/users` | Éditeur | comptes actifs : `id, display_name, email, role, two_factor_enabled, last_login_at` |
| `PATCH /api/users/{id}/role` | Administrateur | `{role}` — 403 sur soi-même ou sur l'admin de `.env`, 422 rôle inconnu |

## Temps réel (WebSocket)
| Canal | Rôle | Messages |
|---|---|---|
| `WS /ws/telegraphe` | Éditeur | 1er message `{type: "auth", token}` (sous 10 s), puis envoi `{content}` ; reçu par tous : `{id, content, created_at, display_name, role_label}`. Fermeture **4401** (jeton absent ou invalide) ou **4403** (rôle), rôle revérifié à chaque envoi, 30 messages/min par compte |
| `GET /api/telegraphe/messages` | Éditeur | les 100 derniers messages |
| `WS /ws/air` | Invité | `{type: "init", hist[48], …}` puis `{sulfur, alert, threshold}` toutes les 1,25 s (mesures `random.gauss` côté Python) |
| `POST /api/air/spike` · `POST /api/air/vent` | Utilisateur | simule une éruption / ventile ; l'Alerte Rouge (> 75 ppm) est inscrite au journal |

## Colonie
| Endpoint | Rôle | Réponse |
|---|---|---|
| `GET /api/events?month=AAAA-MM` | Invité | `{id, event_type, title, event_date, event_time, created_by}` |
| `POST /api/events` · `PUT /api/events/{id}` | Éditeur | `{event_type\|type, event_date\|date, event_time?\|time?, title?}` (titre et heure par défaut selon le type) |
| `DELETE /api/events/{id}` | Éditeur | 204 |
| `GET /api/notes?month=AAAA-MM` | Invité | `{id, user_id, note_date, shift, content, author, updated_at, mine}` |
| `POST /api/notes` | Utilisateur | `{note_date\|date, shift: matin\|soir, content}` — un 2ᵉ envoi sur le même quart **remplace** la note |
| `PUT /api/notes/{id}` · `DELETE /api/notes/{id}` | auteur ou Administrateur | note à jour / 204 — 403 sinon |
| `POST /api/contact` | Invité | `{name, mail, subj, msg}` → 202 `{id}` ; e-mail vers `CONTACT_TO` (Reply-To = l'expéditeur) ; 1 envoi / 30 s par IP |
| `GET /api/logs?limit=60` | Invité | journal des survivants : `{id, actor_label, message, kind, created_at}` |

Le **journal des survivants** est écrit par le serveur au moment où les actions ont lieu (2FA validée,
vote, commande, réapprovisionnement, changement de rôle, note, missive, alerte du moniteur…).
Le **journal d'accès** (`access_logs`) garde une ligne par requête `/api` : utilisateur, IP, méthode,
chemin (sans la chaîne de requête, qui peut contenir un jeton), code de réponse.
Désactivable avec `ACCESS_LOG_ENABLED=false`.
