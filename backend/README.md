# Cendres & Vapeur — API

API FastAPI branchée sur la base **MySQL** de l'équipe (`database/mysql/schema.sql`) et
compatible avec le **front React** : mêmes routes d'authentification que le serveur
`server/` de la branche `mamad`, donc `src/services/authService.js` fonctionne sans modification.

## Démarrage
```bash
# 1. Base MySQL (à la racine du projet) : schéma + données de démo chargés au 1er lancement
docker compose up -d          # MySQL sur 127.0.0.1:3307, phpMyAdmin sur http://localhost:8090

# 2. API (dans backend/)
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # Windows : copy .env.example .env
uvicorn app.main:app --reload --port 8000
```
- Swagger : http://localhost:8000/docs — Santé : http://localhost:8000/health (ou `/api/health`)
- Front React : `VITE_USE_MOCK_AUTH=false` dans son `.env` ; le proxy Vite envoie `/api` vers le port 8000.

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
| `POST /api/auth/register` | `{name, email, password}` | 202 `{sent, expires_in, mode}` — 409 adresse déjà prise, 422 mot de passe faible |
| `POST /api/auth/login` | `{email, password}` | 202 `{sent, expires_in, mode}` — 401 identique que l'adresse existe ou non |
| `POST /api/auth/resend` | `{email}` | 202 — 404 aucune connexion en cours, 429 moins de 30 s depuis le dernier envoi |
| `POST /api/auth/verify-2fa` | `{email, code}` | 200 `{token, role, name}` — 401 code faux/expiré, 429 après 5 essais |
| `GET /api/auth/me` | jeton `Bearer` | profil du citoyen connecté |

- Mots de passe : 8 caractères min., une lettre et un chiffre. Nouveaux comptes hachés en
  `scrypt$sel$empreinte` (même format que `server/users.py`) ; les comptes du seed (bcrypt) sont acceptés.
- Codes 2FA : 6 chiffres tirés avec `secrets`, stockés **hachés** (HMAC-SHA256) dans `two_factor_sessions`,
  valables 5 min, 5 essais, un seul code valable à la fois, consommé à l'usage.
- Jeton JWT (HS256, 2 h) : `sub` = id utilisateur. Le rôle et le nom qu'il contient sont informatifs :
  **le rôle est relu en base à chaque requête**.

## Tests
```bash
pytest
```
Les tests utilisent une base SQLite en mémoire et capturent les e-mails : ni MySQL ni SMTP requis.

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
| Invité | consulter produits, planning, journal, moniteur ; envoyer le formulaire de contact |
| Utilisateur | aimer un produit, valider un code promo, commander, voir ses factures, notes de quart |
| Éditeur | créer/modifier/supprimer des produits, télégraphe de l'ombre |
| Administrateur | gérer les utilisateurs, toutes les commandes, modérer le chat |

## Vitrine et votes (issue #10)
| Endpoint | Rôle | Réponse |
|---|---|---|
| `GET /api/products` | Invité | produits actifs triés par `likes` décroissants, avec `liked` (mon vote) |
| `GET /api/products/{id}` | Invité | détail du produit — 404 inconnu ou retiré |
| `POST /api/products/{id}/like` · `DELETE /api/products/{id}/like` | Utilisateur | produit à jour (`likes`, `liked`) — 401, 403, 404 |

Un seul vote par citoyen et par produit : refaire le même appel ne change rien.

## Panier, remises, commandes, factures (issue #11)
Tous les montants sont **recalculés côté serveur** ; le front n'envoie que ids, quantités et code.
| Endpoint | Corps | Réponse |
|---|---|---|
| `GET /api/cart` | | panier : `items`, `subtotal`, `discount`, `discount_amount`, `total` |
| `POST /api/cart/items` | `{product_id, quantity}` | 201 + panier (quantités additionnées) — 404 produit, 409 stock |
| `PATCH /api/cart/items/{product_id}` | `{quantity}` (0 = retire) | panier |
| `DELETE /api/cart/items/{product_id}` · `DELETE /api/cart` | | panier |
| `POST /api/promos/validate` | `{code, subtotal?}` | `{valid, discount_amount, total…}` sans rien consommer — 404 inconnu, 400 expiré/inactif/épuisé |
| `POST /api/cart/discount` · `DELETE /api/cart/discount` | `{code}` | panier avec remise |
| `POST /api/orders` | `{payment_method?, code?, items?, card?, barter?}` | 201 commande (`status: paid`, `number: FAC-AAAA-NNNN`) |
| `GET /api/orders` · `GET /api/orders/{id}` | `?scope=all` (admin) | commandes (propriétaire ou admin, sinon 404) |
| `GET /api/orders/{id}/invoice` | | facture **HTML** imprimable |
| `GET /api/orders/{id}/invoice.pdf` | | facture **PDF** (téléchargement) |

- La commande est validée en **une transaction** : stock décrémenté, remise consommée, prix figés dans
  `order_items`. Un échec (stock pris entre-temps, code épuisé, paiement refusé) annule tout.
- Paiement simulé : aucune donnée de carte stockée. Sans `card`, accepté ; numéro invalide → 422 ;
  `4000 0000 0000 0002` → 402 (refus). `payment_method: "barter"` + `barter{offered_item,…}` → commande `pending`.
- Les factures demandent le jeton `Bearer` : côté front, `fetch` + `blob` (un simple lien `<a href>` n'enverrait pas le jeton).

## Reste à faire (attendu par le front, voir README de la branche `mamad`)
`PATCH /api/products/{id}`, `/api/events`, `/api/notes`, `/api/users`,
`/api/contact`, `/api/logs`, WebSockets `/ws/air` et `/ws/telegraphe`.
