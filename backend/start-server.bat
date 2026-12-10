@echo off
rem Lance l'API Cendres & Vapeur sur http://127.0.0.1:8000 (Swagger /docs : DOCS_ENABLED=true dans .env)
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
if not exist .env copy .env.example .env
rem Cle de signature des jetons propre a ce PC (remplace une cle vide ou publique comme change-me)
.venv\Scripts\python scripts\ensure_secret.py .env
.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
