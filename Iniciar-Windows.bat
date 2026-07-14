@echo off
REM Torre de Controle da Marca — one-click launcher (Windows)
cd /d "%~dp0"

if not exist ".venv" (
  echo Preparando o ambiente pela primeira vez...
  python -m venv .venv
  if errorlevel 1 (
    echo Python 3 nao encontrado. Instale em https://www.python.org e marque "Add to PATH".
    pause
    exit /b 1
  )
)

call .venv\Scripts\activate.bat
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo Decolando — o navegador abre em instantes (http://localhost:8501)
python -m streamlit run app.py --server.headless false
pause
