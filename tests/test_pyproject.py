"""Garde-fou : le plancher Python ne doit pas dépasser Ubuntu 22.04 LTS (Python 3.10).

Voir docs/architecture/adr-0001-plancher-python.md.
"""

import re
import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = PROJECT_ROOT / "pyproject.toml"

# Plancher maximal autorisé : Python 3.10 (Ubuntu 22.04 LTS, avant-dernière LTS).
PLANCHER_MAX = (3, 10)


def _extraire_version_minimale(requires_python: str) -> tuple[int, int]:
    """Extrait (majeure, mineure) de la borne inférieure d'une spécification requires-python.

    Formats acceptés : ">=3.10", ">=3.10,<4.0", "~=3.10", ">=3.10.0".
    """
    match = re.search(r">=?\s*(\d+)\.(\d+)", requires_python)
    if not match:
        raise ValueError(f"Format requires-python inattendu : {requires_python!r}")
    return int(match.group(1)), int(match.group(2))


def test_plancher_python_ne_depasse_pas_ubuntu_22_04_lts():
    """requires-python ne doit pas exiger plus que Python 3.10 (Ubuntu 22.04 LTS).

    Ubuntu 22.04 LTS (avant-dernière LTS) fournit Python 3.10.
    Monter au-delà exclurait ses utilisateurs sans décision explicite.
    Voir docs/architecture/adr-0001-plancher-python.md.
    """
    with open(PYPROJECT, "rb") as f:
        data = tomllib.load(f)

    requires = data["project"]["requires-python"]
    version_min = _extraire_version_minimale(requires)

    assert version_min <= PLANCHER_MAX, (
        f"Plancher Python {version_min[0]}.{version_min[1]} trop élevé "
        f"(max autorisé : {PLANCHER_MAX[0]}.{PLANCHER_MAX[1]}). "
        f"Ubuntu 22.04 LTS fournit Python 3.10. "
        f"Toute montée de version doit faire l'objet d'un ADR "
        f"(voir docs/architecture/adr-0001-plancher-python.md)."
    )


def test_plancher_python_est_au_moins_3_10():
    """Le plancher doit rester au moins 3.10 (cohérence avec install.sh et la doc)."""
    with open(PYPROJECT, "rb") as f:
        data = tomllib.load(f)

    requires = data["project"]["requires-python"]
    version_min = _extraire_version_minimale(requires)

    assert version_min >= (3, 10), (
        f"Plancher Python {version_min[0]}.{version_min[1]} incohérent : "
        f"install.sh et la documentation annoncent 3.10+."
    )
