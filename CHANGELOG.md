# Changelog

Toutes les évolutions notables du projet sont consignées ici.

Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Versions : [SemVer](https://semver.org/lang/fr/), règles détaillées dans [CONTRIBUTING.md](CONTRIBUTING.md).

## [Non publié]

### Sécurité
- La base MySQL n'écoute plus que sur le PC qui la lance (`MYSQL_BIND=127.0.0.1` par défaut) ; le PC qui partage la base avec l'équipe l'ouvre explicitement, avec une règle de pare-feu (#19).
- Plus aucun mot de passe MySQL par défaut dans `docker-compose.yml` : `MYSQL_ROOT_PASSWORD` et `MYSQL_PASSWORD` sont obligatoires dans le `.env` à la racine (modèle `.env.example`). Procédure pour changer ceux d'une base existante dans le README (#19).
- L'API refuse de démarrer avec une `SECRET_KEY` vide, publique (`change-me`…) ou de moins de 32 caractères, dans tous les environnements ; `start-server.bat` génère une clé aléatoire propre à chaque PC (`scripts/ensure_secret.py`) (#19).
- Limitation des essais : connexion, code 2FA, réinitialisation du mot de passe, envois d'e-mails (par adresse, par IP et au total), inscriptions, codes promo et consultation des produits. Réponse 429 avec `Retry-After` (#19).
- La consultation d'un produit ne fait plus monter son cours qu'une fois par visiteur toutes les 10 minutes : rafraîchir la fiche en boucle ne fait plus flamber le prix (#19).
- L'API lit l'IP réelle des visiteurs derrière le proxy de Vite : limites anti-spam et journal d'accès par visiteur, et non plus communs à tous. Le proxy remplace `X-Forwarded-For` au lieu de le compléter : un visiteur ne peut plus y glisser une fausse adresse (uvicorn la retenait) pour contourner les limites (#19).
- La hausse automatique du cours (consultation, achat) est plafonnée à 3 fois le cours de base : on ne peut plus faire dépasser la capacité de la colonne de prix (#19).
- Troc : au plus 2 trocs en attente par compte et 20 articles par commande payée en troc ; un troc sans réponse depuis 48 h est refusé d'office et son stock remis en vente. Un compte ne peut plus bloquer tout le stock (#19).
- Plus aucun jeton dans une URL : les factures exigent l'en-tête `Authorization` (fin de `?token=`) et le télégraphe reçoit le jeton dans son premier message. Les jetons n'apparaissent plus dans le journal d'uvicorn ni dans l'historique du navigateur (#19).
- En-têtes de sécurité sur l'API (`nosniff`, `X-Frame-Options`, CSP sans script, `no-store`, `no-referrer`) et sur le site servi par Vite (interdiction d'affichage dans un cadre : plus de clickjacking du dashboard) (#19).
- Documentation interactive `/docs` fermée par défaut (`DOCS_ENABLED=true` pour la rouvrir en développement) (#19).
- Télégraphe : 30 messages par minute et par compte (#19).
- Inscription prouvée par e-mail : le compte reste inactif tant que le code reçu n'est pas validé. Inscrire l'adresse de quelqu'un d'autre ne la bloque plus, et `/register` ne révèle plus quelles adresses ont un compte (#19).
- Jetons révocables : changer de mot de passe ferme toutes les sessions ouvertes, et la déconnexion ferme le jeton côté serveur (`POST /api/auth/logout`). Les jetons émis avant cette version sont refusés : chacun se reconnecte une fois (#19).
- Journal : le nom libre du formulaire de contact n'apparaît plus comme auteur (« Bureau de poste », nom marqué non vérifié) : plus de fausse alerte signée « Moniteur » (#19).
- Moniteur d'air : 6 éruptions ou ventilations par compte toutes les 10 minutes, 200 écrans branchés au plus (#19).
- Le front utilise l'API réelle quand `VITE_USE_MOCK` n'est pas défini : le mode simulé ne s'active plus par oubli (#19).
- Versions des dépendances Python figées dans `requirements.txt` (#19).
- Stock : 30 articles par commande, 60 par compte sur 24 h et 10 commandes par heure. Le paiement étant simulé, un compte pouvait vider la boutique sans payer (#19).
- Codes promo : la limite de 20 essais par compte vaut aussi pour le panier (`/api/cart/discount`) et le paiement, qui permettaient encore de deviner les codes (#19).
- Plus rien ne révèle si une adresse a un compte : ni le temps de réponse (mot de passe factice vérifié, e-mails traités après la réponse), ni les refus (limites comptées pour toute adresse) (#19).
- Noms réservés à l'inscription (« Moniteur », « Bureau de poste »…) : plus de fausse alerte signée « Moniteur » dans le journal (#19).
- 240 requêtes `/api` par minute et par IP ; un vote n'écrit plus qu'une ligne de journal par jour, et le journal d'accès ignore les lectures répétées du front : la base ne se remplit plus en boucle (#19).

## [0.4.0] — 2026-12-09

Première version publiée depuis `main` : backend fusionné, application React et tous les modules du cahier des charges.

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
- Inscription, connexion avec code 2FA envoyé par e-mail, mot de passe oublié et connexion par code (#6, #9).
- Vitrine dynamique triée par votes « Pression Populaire », avec la bourse du cuivre : le cours monte à la consultation et à l'achat, chaque variation est inscrite dans `price_history` et signalée par des flèches (#10, #15).
- Panier, codes de remise vérifiés par le serveur, paiement simulé et factures HTML et PDF (#11).
- Télégraphe de l'ombre : chat WebSocket réservé aux éditeurs et administrateurs, messages enregistrés en base (#13).
- Moniteur de toxicité en temps réel (WebSocket) avec passage en Alerte Rouge, journal des survivants et bureau de poste (formulaire de contact par e-mail) (#14, #16, #17).
- Fin du tunnel d'achat : la facture du serveur s'affiche directement dans la page Panier, avec un tampon « PAYÉ » (ou « EN ATTENTE » pour un troc), et se télécharge en PDF sans ouvrir de nouvel onglet (#11).
- Écran Planning de la branche `planning` : vraies dates, vue mois ou semaine, création, modification et suppression des éphémérides et des notes de quart, branché sur l'API (#12).
- Dashboard, onglet Produits : mise en vitrine d'un nouveau produit, modification de la fiche et retrait (#18).
- Dashboard, onglet Remises : création, modification, activation et désactivation des codes de remise. Un code déjà utilisé ne peut pas être supprimé, seulement désactivé (`/api/promos`) (#18).
- Dashboard, onglet Commandes : filtre par statut, livraison, annulation (le stock et le code promo sont rendus) et affichage de la facture (`PATCH /api/orders/{ref}/status`) (#18).
- Dashboard, onglet Troc : liste des propositions et décision. Accepter passe la commande en payée, refuser l'annule (`/api/barters`) (#18).
- Paiement par troc dans le tunnel d'achat : le citoyen propose un objet, une quantité et une valeur estimée ; la commande reste en attente jusqu'à la décision (#11, #18).
- Panier, sous-onglet « Mes commandes » : historique du citoyen connecté avec sa facture (#11).
- Campagne de tests de bout en bout sur un serveur lancé : `backend/scripts/e2e.py` (API, tunnel d'achat, troc, planning, journal, WebSockets, SMTP, proxy du front ; 24 vérifications, refuse de tourner sur une base distante) (#19).
- Test de cohérence des versions : l'API, `frontend/package.json` et le CHANGELOG doivent porter le même numéro (#19).

### Modifié
- Fin du tunnel d'achat : bouton « Mes commandes » à côté de « Retour à la vitrine » (on ne pouvait pas y revenir depuis la facture) (#19).
- Mobile : le tableau « Mes commandes » et les tableaux du dashboard défilent dans leur cadre au lieu d'élargir toute la page (#19).
- Contraste du texte indicatif des champs relevé à 5,9:1, cases à cocher et boutons radio aux couleurs du laiton (#19).
- `docker-compose.yml` : base sur le port 3307 (partageable sur le réseau local), compte applicatif `cendres_app`, mots de passe configurables par `.env`, phpMyAdmin sur `127.0.0.1:8090` (#3).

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

> **Note.** Les tags `v0.1.0`, `v0.2.0` et `v0.3.0` sont des tags légers (non annotés) posés sur la branche `ilija` :
> ils ne font pas partie de l'historique de `main`. On ne les déplace pas (règle de CONTRIBUTING.md).
> Depuis `v0.4.0`, les versions sont publiées depuis `main` uniquement (voir CONTRIBUTING.md)
> et le numéro est le même partout : `frontend/package.json`, l'API et le pied de page du site.

[Non publié]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.4.0...main
[0.4.0]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jocomte/Cendres-et-Vapeurs/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jocomte/Cendres-et-Vapeurs/releases/tag/v0.1.0
