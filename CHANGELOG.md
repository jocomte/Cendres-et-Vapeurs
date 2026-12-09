# Changelog

Toutes les évolutions notables du projet sont consignées ici.

Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Versions : [SemVer](https://semver.org/lang/fr/), règles détaillées dans [CONTRIBUTING.md](CONTRIBUTING.md).

## [Non publié]

### Ajouté
- Arborescence du dépôt : dossiers `backend/`, `frontend/` et `database/` (#1).
- `.gitignore` commun : Python, Node/React/Angular, IDE, fichiers `.env` (#1).
- `CONTRIBUTING.md` : convention SemVer, règles de branches et de commits (#1).
- Ce `CHANGELOG.md`, reconstitué à partir de l'historique de toutes les branches (#1).
- Lien vers la maquette Figma dans le README (#2).
- Schéma MySQL normalisé du cahier des charges (15 tables, clés étrangères, contraintes, index) et données de seed, dans `database/mysql/` (#3).
- Backend FastAPI unique dans `backend/`, fusion des backends des branches `ilija` et `mamad` et de l'écriture du planning de la branche `planning`. Socle d'Ilija (SQLAlchemy, Alembic, tests) avec le contrat d'API attendu par le front React. Détail des choix dans `backend/README.md` (#4, #5, #6, #10 à #17).
- Journal d'accès : chaque requête `/api` est enregistrée dans `access_logs` (#6).
- Création et retrait de produits par les éditeurs (`POST` et `DELETE /api/products`) (#18).
- Application React 19 + Vite dans `frontend/`, reprise de la branche `mamadou` et branchée sur le backend fusionné (#7, #8).
- Fin du tunnel d'achat : la facture du serveur s'affiche directement dans la page Panier, avec un tampon « PAYÉ » (ou « EN ATTENTE » pour un troc), et se télécharge en PDF sans ouvrir de nouvel onglet (#11).
- Écran Planning de la branche `planning` : vraies dates, vue mois ou semaine, création, modification et suppression des éphémérides et des notes de quart, branché sur l'API (#12).
- Dashboard, onglet Produits : mise en vitrine d'un nouveau produit, modification de la fiche et retrait (#18).
- Dashboard, onglet Remises : création, modification, activation et désactivation des codes de remise. Un code déjà utilisé ne peut pas être supprimé, seulement désactivé (`/api/promos`) (#18).
- Dashboard, onglet Commandes : filtre par statut, livraison, annulation (le stock et le code promo sont rendus) et affichage de la facture (`PATCH /api/orders/{ref}/status`) (#18).
- Dashboard, onglet Troc : liste des propositions et décision. Accepter passe la commande en payée, refuser l'annule (`/api/barters`) (#18).
- Paiement par troc dans le tunnel d'achat : le citoyen propose un objet, une quantité et une valeur estimée ; la commande reste en attente jusqu'à la décision (#11, #18).
- Panier, sous-onglet « Mes commandes » : historique du citoyen connecté avec sa facture (#11).
- Dashboard, onglet Utilisateurs : un administrateur peut supprimer un compte (`DELETE /api/users/{id}`). Un compte qui a passé des commandes est anonymisé et désactivé plutôt qu'effacé, pour garder les factures ; ses trocs en attente sont annulés (#18).

### Modifié
- `docker-compose.yml` : base sur le port 3307 (partageable sur le réseau local), compte applicatif `cendres_app`, mots de passe configurables par `.env`, phpMyAdmin sur `127.0.0.1:8090` (#3).

### En cours sur les branches (pas encore fusionné dans `main`)

Ces travaux existent sur GitHub mais ne sont pas encore dans `main`.
Ils seront déplacés dans une section de version au moment de leur fusion.

**Application React** — branche `mamadou`
- Application React 19 + Vite issue de la maquette HTML : vitrine, panier, planning, moniteur, télégraphe, bureau de poste, journal, dashboard, avec un mode simulé sans serveur (#7, #8) — 2026-11-30.
- Inscription, connexion et code 2FA envoyé par e-mail (SMTP), comptes stockés en MySQL (#6, #9) — 2026-12-01.
- Récupération de compte : mot de passe oublié, réinitialisation, connexion par code — 2026-12-04.
- Vitrine, likes, codes promo, commandes et facture HTML reliés à l'API ; fluctuation des prix enregistrée dans `price_history` ; télégraphe de l'ombre en WebSocket, réservé aux éditeurs et administrateurs (#10, #11, #13, #15) — 2026-12-07.
- Moniteur de toxicité en temps réel (WebSocket) avec Alerte Rouge, journal des survivants et formulaire de contact par e-mail (#14, #16, #17) — 2026-12-08.

**Planning** — branche `planning`
- Éphémérides et notes de quart (matin / soir) enregistrées en SQL, avec création, modification et suppression (#12) — 2026-12-04.

**Backend FastAPI** — branche `ilija`
- Backend aligné sur la base MySQL et sur l'authentification 2FA de la branche `mamad` — 2026-12-03.
- Tunnel d'achat, panier côté serveur, gestion des remises et factures PDF (#11) — 2026-12-04.
- Vitrine dynamique et votes « Pression Populaire » (#10) — 2026-12-07.

## [0.3.0] — 2026-12-01

### Ajouté
- Hiérarchie des 4 rôles (Invité, Utilisateur, Éditeur, Administrateur), authentification JWT et tests de contrôle d'accès (#5).

## [0.2.0] — 2026-12-01

### Ajouté
- Modèles de données SQL, migrations Alembic et données de seed (#3).

## [0.1.0] — 2026-12-01

### Ajouté
- Socle de l'API REST FastAPI : erreurs renvoyées en JSON, CORS, route de santé (#4).
- Fichier `docker-compose.yml` (#1).
- README initial (#1).

> **Note.** Les tags `v0.1.0`, `v0.2.0` et `v0.3.0` ont été posés sur la branche `ilija`, pas sur `main`.
> Les numéros affichés ailleurs ne correspondent pas : `package.json` est en `0.3.0` sur `mamad`,
> et le pied de page du site affiche « API REST v0.4.2 ». À partir de maintenant, les versions sont
> publiées depuis `main` uniquement (voir CONTRIBUTING.md), et la prochaine sera `v0.4.0`.

[Non publié]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.3.0...main
[0.3.0]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jocomte/Cendres-et-Vapeurs/releases/tag/v0.1.0
