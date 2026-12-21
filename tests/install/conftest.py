"""Configuration pytest propre aux tests d'installation (Lot 3).

Les tests marqués ``slow`` (installation complète avec pip) sont ignorés par
défaut afin que « pytest tests/ -q » reste rapide et verte. On les exécute sur
demande via « pytest tests/install -m slow » ou « --runslow ».
"""

import pytest


def pytest_configure(config: pytest.Config) -> None:
    """Déclare le marqueur « slow » auprès de pytest."""
    config.addinivalue_line(
        "markers",
        "slow: test lent (installation complète avec pip) — ignoré par défaut, "
        "exécutable via « pytest -m slow » ou « --runslow ».",
    )


def pytest_addoption(parser: pytest.Parser) -> None:
    """Ajoute l'option --runslow pour forcer l'exécution des tests lents."""
    parser.addoption(
        "--runslow",
        action="store_true",
        default=False,
        help="exécute les tests marqués slow (installation complète avec pip)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list) -> None:
    """Ignore les tests « slow » sauf demande explicite (-m slow ou --runslow)."""
    markexpr = getattr(config.option, "markexpr", "") or ""
    if config.getoption("--runslow") or "slow" in markexpr:
        return
    skip_slow = pytest.mark.skip(
        reason="test lent : lancer avec « -m slow » ou « --runslow »"
    )
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)
