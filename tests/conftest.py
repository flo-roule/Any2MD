"""Configuration commune des tests Any2MD."""

import sys
from pathlib import Path

# Rend le package `any2md` importable depuis la racine du projet,
# quel que soit le répertoire depuis lequel pytest est lancé.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
