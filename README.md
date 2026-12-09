# Cendres et Vapeurs

Projet collaboratif **Cendres et Vapeurs** : comptoir de troc d'une colonie post-apocalyptique
(TP Fullstack — API REST Python, application web, base SQL, temps réel).

## Maquette

Maquette Figma : https://www.figma.com/design/hHW24hvI6zxiHCWoUSrcXH/Cendres-et-Vapeur-%E2%80%94-Maquette?node-id=0-1&t=H2VoEHzlfXncAvnQ-1

## Arborescence

| Dossier | Contenu |
|---|---|
| [`backend/`](backend/) | API REST Python (FastAPI), WebSockets, e-mails, tests |
| [`frontend/`](frontend/) | Application web (React + Vite) |
| [`database/`](database/) | Schéma SQL, données de seed, migrations |

## Lancer le projet

| Étape | Commande | Adresse |
|---|---|---|
| 1. Base MySQL (si vous n'utilisez pas celle de l'équipe) | `docker compose up -d` | `localhost:3307` |
| 2. API | `backend/start-server.bat` (détails : [backend/README.md](backend/README.md)) | http://127.0.0.1:8000/docs |
| 3. Site | `cd frontend`, `npm install`, puis `npm run dev` (détails : [frontend/README.md](frontend/README.md)) | http://localhost:5173 |

Sans API ni base, le site tourne aussi en **mode simulé** : `VITE_USE_MOCK=true` dans `frontend/.env`.

## Base de données

La base MySQL de développement se lance avec Docker :

```bash
docker compose up -d
```

| Service | Adresse | Identifiants par défaut |
|---|---|---|
| MySQL 8.4 | `localhost:3307`, base `cendres_et_vapeurs` | `cendres_app` / `local-dev-app` (root : `local-dev-root`) |
| phpMyAdmin | http://localhost:8090 | connexion automatique en root |

Les identifiants se changent dans un fichier `.env` à la racine (`MYSQL_ROOT_PASSWORD`, `MYSQL_USER`,
`MYSQL_PASSWORD`, `MYSQL_DATABASE`). Ils sont réservés au développement.

Le schéma ([`database/mysql/schema.sql`](database/mysql/schema.sql)) et les données de démonstration
([`database/mysql/seed.sql`](database/mysql/seed.sql)) sont chargés **uniquement à la première création**
de la base. Pour repartir d'une base neuve : `docker compose down -v` puis `docker compose up -d`
(efface toutes les données). `schema.sql` commence par des `DROP TABLE` : ne l'exécutez pas à la main
sur une base qui contient des données.

Par défaut, le port 3307 est ouvert sur le réseau local pour que l'équipe puisse partager une base.
Pour le limiter à votre PC, ajoutez `MYSQL_BIND=127.0.0.1` dans le `.env`.

## Contribuer

- [CONTRIBUTING.md](CONTRIBUTING.md) : versions (SemVer), branches et règles de commits.
- [CHANGELOG.md](CHANGELOG.md) : historique des versions.
