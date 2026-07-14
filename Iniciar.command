#!/bin/bash
# Torre de Controle da Marca — one-click launcher (macOS)
# Creates a local virtualenv on first run, installs dependencies and starts the app.
cd "$(dirname "$0")" || exit 1

if [ ! -d ".venv" ]; then
  echo "✈  Preparando o ambiente pela primeira vez (só demora nesta vez)..."
  python3 -m venv .venv || { echo "Python 3 não encontrado. Instale em https://www.python.org"; read -r; exit 1; }
fi

source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo "🛫 Decolando — o navegador abre em instantes (http://localhost:8501)"
exec python -m streamlit run app.py --server.headless false
