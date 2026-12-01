# Cendres & Vapeur — API

## Démarrage
```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```
- Swagger : http://localhost:8000/docs
- Santé : http://localhost:8000/health

## Migrations
```bash
alembic revision --autogenerate -m "feat(db): ajout table users"
alembic upgrade head
```

## Tests
```bash
pytest
```

## Format d'erreur (toutes les routes)
`{"status": 404, "detail": "Ressource introuvable."}`
