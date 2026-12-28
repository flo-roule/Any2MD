#!/usr/bin/env bash
# Tous les contrôles du projet : ce que lance la CI (Baguette), à lancer avant une PR.
set -u
cd "$(dirname "$0")/.."
export PYTHON="${PYTHON:-.venv/bin/python}"

echo "== Tests"
"$PYTHON" -m pytest tests/ -v || exit 1

echo "== Documentation"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 11))' || { echo "Python 3.11+ requis pour tools/documenter.py"; exit 1; }
if git rev-parse -q --verify origin/main >/dev/null; then
  "$PYTHON" tools/documenter.py impact --base origin/main --sarif documentation-impact.sarif || exit 1
fi
"$PYTHON" tools/documenter.py controler --sarif documentation-controle.sarif || exit 1

if command -v "${MMDC:-mmdc}" >/dev/null 2>&1; then
  echo "== Diagrammes"
  "$PYTHON" tools/documenter.py diagrammes --sarif documentation-diagrammes.sarif || exit 1
else
  echo "-- ignoré : Diagrammes (mermaid-cli absent)"
fi
