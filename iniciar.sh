#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  if command -v python3.14 >/dev/null; then
    python3.14 -m venv .venv
  elif command -v uv >/dev/null; then
    uv venv --python 3.14 .venv
  else
    echo "Instala Python 3.14 con venv o uv." >&2
    exit 1
  fi
fi
if ! .venv/bin/python -c "import openpyxl, defusedxml" 2>/dev/null; then
  if .venv/bin/python -m pip --version >/dev/null 2>&1; then
    .venv/bin/python -m pip install --no-index --find-links wheels -r requirements-offline.txt
  else
    uv pip install --python .venv/bin/python --no-index --find-links wheels -r requirements-offline.txt
  fi
fi
case "${1:-}" in
  --test) exec .venv/bin/python -m unittest discover -s tests -v ;;
  "") if ! .venv/bin/python -c 'import tkinter' 2>/dev/null; then
          echo "Falta Tkinter para Python 3.14. Usa bash iniciar.sh --demo o instala Tkinter." >&2
          exit 1
      fi ;;
esac
exec .venv/bin/python main.py "$@"
