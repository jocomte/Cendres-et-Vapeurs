# Cendres & Vapeur — Front-End React

Conversion en React de la maquette HTML du comptoir de troc « Cendres & Vapeur »
(TP Fullstack, février 2026).

Stack : **React 19 + Vite**, React Router, Axios, Lucide React, CSS classique.

---

## Démarrer

```bash
npm install      # une seule fois, installe les dépendances
npm run dev      # lance le site sur http://localhost:5173
npm run build    # version de production dans dist/
npm run lint     # vérifie le code (oxlint)
```

### Comptes de démo (mode simulé)

| Étape | Valeur |
|---|---|
| Adresse | `ada.ferraille@zone-franche.org` (pré-remplie) |
| Mot de passe | n'importe lequel, 4 caractères minimum |
| Accréditation | Utilisateur, Éditeur ou Administrateur |
| Code 2FA | `418207` (affiché dans la fausse boîte Mailtrap) |
| Codes promo | `VAPEUR10`, `CUIVRE5`, `CONSEIL20` |
| Carte de test | `4242 4242 4242 4242` |

---

## Connexion réelle : inscription + code 2FA envoyé par e-mail (SMTP)

Le dossier `server/` contient une petite API **FastAPI** qui gère l'inscription,
la vérification du mot de passe et l'envoi du code 2FA par SMTP (issue #9).
Le mot de passe SMTP reste sur le serveur : il n'est jamais visible dans le code React.

### 1. Démarrer MySQL

À la racine, configure les variables `MYSQL_*` de `.env.example` dans ton `.env`
(ne remplace pas les variables Vite déjà présentes), puis démarre la base :

```bash
docker compose up -d
```

La base est disponible sur `127.0.0.1:3307` et phpMyAdmin sur
http://localhost:8090. Le schéma et les données de démonstration sont chargés
uniquement lors de la première création du volume MySQL. `schema.sql` contient
des `DROP TABLE` : ne l'exécute pas manuellement sur une base contenant des données.
Les comptes et mots de passe présents dans `seed.sql` sont réservés au développement.

Dans `server/`, copie `.env.example` en `.env` (ou ajoute ses variables MySQL à ton
fichier `.env` existant). L'API utilise MySQL par défaut; définis explicitement
`MYSQL_HOST=` pour revenir au mode local `server/users.json`. Au démarrage, les comptes
JSON locaux sont importés sans écraser les comptes déjà présents; `ADMIN_EMAIL` et
`ADMIN_PASSWORD`, s'ils sont configurés, sont provisionnés comme compte `admin` dans MySQL.

### 2. Configurer l'envoi des e-mails

- **Gmail** (les e-mails arrivent vraiment dans la boîte) : activer la validation
  en deux étapes du compte Google, créer un *mot de passe d'application* sur
  https://myaccount.google.com/apppasswords et le coller dans `SMTP_PASSWORD`.
  `SMTP_USER` et `SMTP_FROM` = votre adresse Gmail.
- **Mailtrap Sandbox** (outil cité dans le PDF) : les e-mails sont capturés dans
  la boîte de test Mailtrap, ils n'arrivent pas chez le destinataire.

Mettre `ADMIN_EMAIL`, `ADMIN_PASSWORD` et `ADMIN_NAME` dans `server/.env` pour
configurer le compte administrateur.

### 3. Lancer le serveur (deuxième terminal)

```bash
cd server
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS / Linux : source .venv/bin/activate)
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Doc interactive des endpoints : http://localhost:8000/docs

### 4. Côté front

`.env` à la racine : `VITE_USE_MOCK_AUTH=false` (vraie connexion), le reste du site
peut rester simulé (`VITE_USE_MOCK=true`). Relancer `npm run dev` après modification du `.env`.

| Endpoint | Rôle |
|---|---|
| `POST /api/auth/register` | crée le compte (mot de passe haché scrypt) et envoie un code |
| `POST /api/auth/login` | vérifie le mot de passe et envoie un code |
| `POST /api/auth/resend` | renvoie un code (1 envoi max toutes les 30 s) |
| `POST /api/auth/verify-2fa` | vérifie le code → `{ token, role, name }` (JWT valable 2 h) |

Les nouveaux comptes MySQL sont stockés avec un hash scrypt salé; les comptes de
démonstration seedés utilisent bcrypt. En mode JSON, les comptes restent dans
`server/users.json`.

Sécurité : code à 6 chiffres tiré au hasard (module `secrets`), stocké haché, expiré
après 5 min, 5 essais maximum ; le rôle n'est accordé qu'après le code 2FA ; jeton
expiré → session effacée ; message d'erreur identique si l'adresse n'existe pas
(on ne révèle pas quels comptes existent).

## Mode simulé / mode API

Le fichier `.env` contient un interrupteur :

```
VITE_USE_MOCK=true                    # true = tout est simulé dans le navigateur
VITE_API_URL=http://localhost:8000    # adresse de l'API FastAPI
```

Quand le back est prêt : `VITE_USE_MOCK=false`, puis relancer `npm run dev`.
Les pages ne changent pas : seuls les fichiers de `src/services/` savent d'où
viennent les données.

| Fonctionnalité | Simulé aujourd'hui | Ce qu'il faut côté serveur |
|---|---|---|
| Connexion + 2FA | **réelle** via `server/` (`VITE_USE_MOCK_AUTH=false`), ou code fixe `418207` en démo | voir la section ci-dessus |
| Produits, votes | données de `src/data/products.js` | `GET /api/products`, ★`GET /api/products/:id`, `POST/DELETE /api/products/:id/like`, `PATCH /api/products/:id` |
| Bourse du cuivre | calcul dans `ShopContext` | idéalement calculée par le serveur |
| Remises | `src/data/products.js` | `POST /api/promos/validate` |
| Commandes, facture | en mémoire | `GET/POST /api/orders`, ★`GET /api/orders/:num/invoice` |
| Planning | `src/data/planning.js` | `GET /api/events?month=2026-02` |
| Notes de quart | **localStorage** (persistance de démo) | ★`GET/POST /api/notes`, liées à l'id du citoyen (JWT) |
| Moniteur d'air | valeurs aléatoires toutes les 1,25 s | ★`WS /ws/air` → `{ "sulfur": 52.3 }` (random.gauss côté Python) |
| Télégraphe | réponses automatiques | ★`WS /ws/telegraphe` → `{ who, role, t, text }` |
| Bureau de poste | id aléatoire | `POST /api/contact` → envoi SendGrid/Mailtrap, réponse 202 |
| Journal | en mémoire | ★`GET /api/logs` |
| Utilisateurs | en mémoire | `GET /api/users`, `PATCH /api/users/:id/role` |

★ = endpoint cité dans la maquette. **Les autres sont des propositions à valider
avec l'équipe back** : le PDF ne définit aucun endpoint.

Les erreurs de l'API sont attendues au format FastAPI : `{ "detail": "..." }`.
L'intercepteur Axios (`src/services/api.js`) les transforme en `{ status, detail }`,
affichées dans le toast façon JSON.

---

## Architecture

```
src/
├── main.jsx                 # point d'entrée : Router + contextes
├── App.jsx                  # déclaration des routes (protégées par niveau)
├── config.js                # lecture du .env
├── constants/roles.js       # rôles, niveaux, liste des pages du menu
├── data/                    # données de démo (remplacent la base SQL)
├── utils/format.js          # fonctions utilitaires (format €, e-mail, nom…)
├── services/                # appels API (Axios) + version simulée
├── hooks/                   # useInterval, useWebSocket, useRouteTransition
├── context/                 # état global partagé (voir ci-dessous)
├── components/              # composants réutilisables, rangés par domaine
│   ├── layout/              # Header, Navigation, Footer, Toast, Loader, ProtectedRoute…
│   ├── shop/ cart/ planning/ monitor/ contact/ dashboard/
│   └── icons.jsx            # engrenages et flèches de laiton sur mesure
├── pages/                   # les 10 pages
└── styles/
    ├── global.css           # thème Cuivre & Suie (variables, boutons, plaques…)
    ├── layout.css           # header, nav, footer, toast, loader
    └── pages/*.css          # un fichier par page
```

### Les contextes (état global)

| Contexte | Rôle |
|---|---|
| `UIContext` | toast d'erreur, écran de chargement à rouages |
| `LogContext` | journal des survivants (utilisé par presque tout) |
| `AuthContext` | rôle, connexion en 2 étapes, invité, déconnexion (JWT en sessionStorage) |
| `AirContext` | taux de soufre, historique, mode Alerte rouge (`body.alert`) |
| `ShopContext` | produits, bourse, votes, panier, remises, paiement, commandes |
| `ChatContext` | messages du télégraphe (WebSocket en mode API) |

Ils sont empilés dans `context/AppProviders.jsx`. L'ordre compte : un contexte
peut utiliser ceux qui sont au-dessus de lui.

### Droits d'accès

- `constants/roles.js` → `PAGES` donne le niveau requis de chaque page
  (0 invité, 1 utilisateur, 2 éditeur, 3 admin).
- Clic sur une page verrouillée → toast 401/403, on reste sur place (`Navigation.jsx`).
- URL tapée à la main → même toast puis retour à la vitrine (`ProtectedRoute.jsx`).

### Accessibilité (consigne A11Y du PDF)

`aria-label` sur les boutons d'action, focus visible en laiton, navigation au
clavier (onglets du dashboard aux flèches ←/→), focus déplacé sur le contenu à
chaque changement de page, animations coupées si `prefers-reduced-motion`.

---

## Différences volontaires avec la maquette

- URL propres (`/vitrine`) au lieu de `#vitrine` (BrowserRouter).
- Session conservée au rechargement de la page (sessionStorage).
- Notes de quart conservées au rechargement (localStorage, en attendant l'API).
- Numéro de facture sur 4 chiffres (`FAC-2026-0042`).
- Espace sous le header corrigé : dans la maquette, le padding de `.wrap`
  écrasait celui de `main`.
- Onglets du dashboard utilisables aux flèches du clavier.

## Finitions visuelles (v0.2.0)

Même identité Cuivre & Suie, avec plus de détail :

- polices hébergées dans le projet (`@fontsource`), qui marchent même sans Internet ;
- plaques rivetées (4 rivets en `radial-gradient`), boutons en laiton poli, champs creusés ;
- en-tête sur deux étages, avec un rail de navigation collant et une icône Lucide par page ;
- décor d'ambiance : grain de suie, volutes de vapeur, engrenages fantômes ;
- **manomètre à aiguille** en SVG sur le moniteur, courbe lumineuse remplie ;
- alerte rouge : bandes de danger animées et halo rouge sur les bords de l'écran ;
- éclair de couleur à chaque variation de cours, entrée des pages en cascade ;
- facture sur papier vieilli avec un tampon « PAYÉ », timbre sur l'aperçu d'e-mail ;
- toutes les animations sont coupées si « réduire les animations » est activé (A11Y).
