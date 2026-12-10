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
| 2. API | `backend/start-server.bat` (détails : [backend/README.md](backend/README.md)) | http://127.0.0.1:8000/api/health (Swagger `/docs` avec `DOCS_ENABLED=true`) |
| 3. Site | `cd frontend`, `npm install`, puis `npm run dev` (détails : [frontend/README.md](frontend/README.md)) | http://localhost:5173 |

Sans API ni base, le site tourne aussi en **mode simulé** : `VITE_USE_MOCK=true` dans `frontend/.env`.
Sans ce réglage, c'est toujours l'API réelle : le mode simulé (rôle choisi librement) ne s'active jamais par oubli.
Le site et l'API restent en HTTP sur la machine locale : ne les ouvrez pas au réseau (voir [backend/README.md](backend/README.md#http-ou-https)).

## Base de données

La base MySQL de développement se lance avec Docker. Copiez d'abord [`.env.example`](.env.example) en `.env`
à la racine et choisissez les mots de passe (`MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD`) : docker compose refuse
de démarrer sans eux. Reportez `MYSQL_PASSWORD` dans `DATABASE_URL` de `backend/.env`.

```bash
docker compose up -d
```

| Service | Adresse | Identifiants |
|---|---|---|
| MySQL 8.4 | `localhost:3307`, base `cendres_et_vapeurs` | `cendres_app` / `MYSQL_PASSWORD` du `.env` |
| phpMyAdmin | http://localhost:8090 (ce PC uniquement) | connexion automatique en root |

Le schéma ([`database/mysql/schema.sql`](database/mysql/schema.sql)) et les données de démonstration
([`database/mysql/seed.sql`](database/mysql/seed.sql)) sont chargés **uniquement à la première création**
de la base. Pour repartir d'une base neuve : `docker compose down -v` puis `docker compose up -d`
(efface toutes les données). `schema.sql` commence par des `DROP TABLE` : ne l'exécutez pas à la main
sur une base qui contient des données.

Par défaut, le port 3307 n'écoute que sur votre PC (`127.0.0.1`). Seul le PC qui partage la base avec
l'équipe l'ouvre au réseau, avec `MYSQL_BIND=0.0.0.0` dans le `.env` **et** une règle de pare-feu qui
n'autorise que les PC de l'équipe (PowerShell administrateur, adresses à adapter) :

```powershell
New-NetFirewallRule -DisplayName "MySQL equipe Cendres" -Direction Inbound -Protocol TCP -LocalPort 3307 `
  -RemoteAddress 10.45.31.10,10.45.31.11 -Action Allow
```

### Sécuriser la base

Jusqu'à la v0.4.0, `docker-compose.yml` donnait des mots de passe par défaut (`local-dev-app`,
`local-dev-root`) : ils sont publics sur GitHub. Les variables du `.env` ne servent qu'à la **création**
de la base : sur une base existante, changez les mots de passe dans MySQL, **avant** de modifier le `.env`.

1. Générez deux mots de passe : `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
2. Ouvrez la console MySQL (mot de passe root actuel demandé) : `docker compose exec db mysql -uroot -p`
3. Exécutez, avec vos nouveaux mots de passe :
   ```sql
   ALTER USER 'root'@'%' IDENTIFIED BY 'nouveau-root';
   ALTER USER 'root'@'localhost' IDENTIFIED BY 'nouveau-root';
   ALTER USER 'cendres_app'@'%' IDENTIFIED BY 'nouveau-app';
   ```
4. Reportez-les dans le `.env` à la racine (`MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD`) et dans `DATABASE_URL`
   de `backend/.env`, puis `docker compose up -d` (le conteneur est recréé, les données restent).
5. Les coéquipiers qui utilisent une base partagée mettent à jour `DATABASE_URL` dans leur `backend/.env`.

## Contribuer

- [CONTRIBUTING.md](CONTRIBUTING.md) : versions (SemVer), branches et règles de commits.
- [CHANGELOG.md](CHANGELOG.md) : historique des versions.
