# Intégration du backend panier / commandes / factures

Cette version conserve le serveur FastAPI d'authentification déjà présent dans `server/`.
Les nouvelles routes utilisent les tables existantes de `database/mysql/schema.sql` :
`users`, `roles`, `products`, `discounts`, `orders`, `order_items`, `barter_transactions` et `product_likes`.
Aucune nouvelle table ni migration n'est requise.

## Installation

1. Depuis la racine du projet, démarrer MySQL :
   ```powershell
   docker compose up -d
   ```
2. Ouvrir un terminal dans `server/` et lancer :
   ```powershell
   .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn main:app --reload --port 8000
   ```
   Ou double-cliquer sur `server/start-server.bat`.
3. Vérifier `http://localhost:8000/docs` et `http://localhost:8000/api/health`.
4. Pour activer les appels API réels du frontend, créer/modifier le `.env` à la racine du projet :
   ```env
   VITE_USE_MOCK=false
   ```
   Puis relancer Vite (`npm run dev`).

La configuration MySQL du serveur est lue depuis `server/.env` et doit correspondre à la base du `docker-compose.yml` :
`MYSQL_HOST=127.0.0.1`, `MYSQL_PORT=3307`, `MYSQL_DATABASE=cendres_et_vapeurs`, `MYSQL_USER=cendres_app`, `MYSQL_PASSWORD=local-dev-app`.

## Routes ajoutées

- `GET /api/products`, `GET /api/products/{id}`
- `POST/DELETE /api/products/{id}/like`, `PATCH /api/products/{id}`
- `GET /api/cart`, `POST /api/cart/items`, `PATCH/DELETE /api/cart/items/{product_id}`, `DELETE /api/cart`
- `POST /api/cart/discount`, `DELETE /api/cart/discount`
- `POST /api/promos/validate`
- `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{id-ou-numero}`
- `GET /api/orders/{id-ou-numero}/invoice` (HTML imprimable)
- `GET /api/orders/{id-ou-numero}/invoice.pdf` (PDF téléchargeable)

Le frontend transmet les identifiants de produits, quantités, code promo et données de carte de test. Les prix, stocks et remises sont recalculés côté serveur. Les données de carte ne sont jamais enregistrées. La carte `4000 0000 0000 0002` simule un refus ; `4242 4242 4242 4242` simule un paiement accepté.

## Important

- Les routes boutique nécessitent un JWT de compte connecté, émis par le système d'authentification existant. Les visiteurs peuvent consulter le catalogue, mais doivent se connecter pour panier/commande.
- La facture PDF/HTML est générée depuis les données SQL enregistrées, pas depuis les montants calculés dans le navigateur.
- Cette archive a été vérifiée statiquement (syntaxe Python compilée et contrats frontend/backend alignés). Elle n'a pas pu être testée contre un serveur MySQL réel dans l'environnement de préparation : il faut effectuer le test d'intégration après démarrage de Docker.
