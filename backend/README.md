# Cendres & Vapeur — API

## Démarrage
```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload
```
- Swagger : http://localhost:8000/docs — Santé : http://localhost:8000/health

## Tests
```bash
pytest
```

## Format d'erreur (toutes les routes)
`{"status": 404, "detail": "Ressource introuvable."}`

## Contrôle d'accès (RBAC)
Quatre niveaux : Invité 0 < Utilisateur 1 < Éditeur 2 < Administrateur 3.
Chaque route déclare son rôle minimal :

```python
from app.core.deps import require_role
from app.core.roles import Role

@router.post("/api/products", status_code=201)
def create_product(data: ProductIn, user = Depends(require_role(Role.EDITOR))):
    ...
```
- Pas de jeton sur une route protégée : **401**. Jeton valide mais rôle insuffisant : **403**.
- Le jeton ne contient que l'identité ; le rôle est relu en base à chaque requête
  (un compte rétrogradé ou désactivé perd ses droits immédiatement).

### Qui peut quoi
| Rôle minimal | Actions |
|---|---|
| Invité (aucun jeton) | consulter produits, planning, journal, moniteur ; envoyer le formulaire de contact |
| Utilisateur | voter, valider un code promo, commander, voir ses factures, notes de quart |
| Éditeur | créer/modifier/supprimer des produits, télégraphe de l'ombre |
| Administrateur | gérer les utilisateurs, toutes les commandes, modérer le chat |
