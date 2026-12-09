# Contribuer à Cendres et Vapeurs

Règles communes de l'équipe pour le dépôt : arborescence, versions, branches et commits.
Elles servent aussi à la soutenance (J10) : chaque membre doit pouvoir retrouver et justifier ses propres commits.

## 1. Arborescence

```
Cendres-et-Vapeurs/
├── backend/      API REST Python (FastAPI), WebSockets, envoi des e-mails, tests
├── frontend/     Application web (React + Vite) : pages, composants, styles
├── database/     Schéma SQL, données de seed, migrations
├── docker-compose.yml   Base MySQL + phpMyAdmin pour le développement
├── CHANGELOG.md  Historique des versions
└── CONTRIBUTING.md
```

Chaque partie garde ses propres dépendances (`backend/requirements.txt`, `frontend/package.json`)
et son propre modèle de configuration (`.env.example`).

## 2. Versions : SemVer

Le projet suit le [versionnage sémantique](https://semver.org/lang/fr/) : `MAJEUR.MINEUR.CORRECTIF`, par exemple `0.4.1`.

| Partie | On l'augmente quand… | Exemple |
|---|---|---|
| **MAJEUR** | on casse la compatibilité (route d'API supprimée ou renommée, format JSON changé, schéma SQL incompatible). | `1.4.2` → `2.0.0` |
| **MINEUR** | on ajoute une fonctionnalité sans rien casser (un nouveau module, une nouvelle route). | `0.4.1` → `0.5.0` |
| **CORRECTIF** | on corrige un bug sans ajouter de fonctionnalité. | `0.4.1` → `0.4.2` |

Quand on augmente un chiffre, les chiffres à sa droite repassent à 0.

**Règles du projet**

- Tant que le projet est en développement, la version reste en `0.x.y`. **`1.0.0` est la version présentée à la soutenance.**
- Le numéro de version est le même partout : `frontend/package.json`, la version de l'API (FastAPI) et le tag git.
- Une version est publiée **uniquement depuis `main`**, après la fusion des pull requests concernées :
  1. mettre à jour le numéro de version dans `frontend/package.json` et dans l'API ;
  2. déplacer les entrées de la section « Non publié » du `CHANGELOG.md` vers une nouvelle section datée ;
  3. créer un tag annoté et l'envoyer :
     ```bash
     git tag -a v0.4.0 -m "v0.4.0 - Planning et notes de quart"
     git push origin v0.4.0
     ```
- On ne déplace jamais un tag déjà poussé. Si une version contient une erreur, on publie un correctif (`v0.4.1`).

## 3. Branches

- `main` contient uniquement du code qui fonctionne. **On ne commite pas directement sur `main`** : tout passe par une pull request relue par au moins un autre membre.
- Une branche par issue, créée depuis `main` à jour, nommée `type/numéro-sujet` :
  ```bash
  git switch main
  git pull
  git switch -c feat/12-planning
  ```
  Exemples : `feat/14-moniteur-toxicite`, `fix/6-access-logs`, `docs/1-semver`.
- Avant d'ouvrir la pull request, on récupère les derniers changements de `main` et on vérifie que tout fonctionne encore (tests, build, lint).
- La description de la pull request contient `Closes #numéro` pour fermer l'issue automatiquement à la fusion.
  Une issue n'est fermée que lorsque son code est **fusionné dans `main`** et que toutes ses cases sont cochées.

## 4. Commits

Les messages suivent la convention [Conventional Commits](https://www.conventionalcommits.org/fr/) :

```
type(portée): résumé court à l'impératif (#issue)

Explication facultative : pourquoi ce changement, ce qu'il implique.
```

**Types**

| Type | Usage |
|---|---|
| `feat` | nouvelle fonctionnalité |
| `fix` | correction de bug |
| `docs` | documentation uniquement |
| `style` | mise en forme, CSS sans changement de comportement |
| `refactor` | réécriture sans changement de comportement |
| `test` | ajout ou correction de tests |
| `build` / `chore` | dépendances, Docker, configuration, outillage |

**Portées** : `api`, `db`, `auth`, `rbac`, `shop`, `cart`, `planning`, `telegraphe`, `moniteur`, `bourse`, `poste`, `journal`, `admin`, `ui`, `a11y`, `docker`.

**Exemples**

```
feat(planning): ajouter la suppression d'une note de quart (#12)
fix(auth): refuser un code 2FA expiré (#6)
docs: documenter la convention SemVer (#1)
```

**Règles**

- **Un commit = un changement logique.** On ne mélange pas une nouvelle fonctionnalité, une correction et du reformatage dans le même commit.
- Le projet doit fonctionner après chaque commit (pas de commit « WIP » sur une branche partagée).
- Le résumé fait moins de 72 caractères, sans point final.
- On commite avec son propre compte git (`git config user.name` et `user.email`), pour que la contribution de chacun soit visible à la soutenance.
- Jamais de secret dans un commit : mots de passe, clés, fichiers `.env`. Seuls les `.env.example` sont versionnés.
- Pas de fichiers générés ni lourds : `node_modules/`, `dist/`, `.venv/`, archives `.zip`, PDF du sujet.
