@echo off
REM Lance le serveur FastAPI (double-clic). Installe tout la premiere fois.
cd /d "%~dp0"
if not exist .venv (
  echo Creation de lenvironnement Python...
  python -m venv .venv
)
call .venv\Scripts\activate
echo Installation des dependances...
pip install -q -r requirements.txt
if not exist .env (
  copy .env.example .env >nul
  echo Fichier .env cree : remplissez-le avec votre Gmail pour de vrais e-mails.
)
uvicorn main:app --reload --port 8000
pause
