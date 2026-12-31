# ADR-0001 — Plancher Python : 3.10 (Ubuntu 22.04 LTS)

- **Date** : 2024-12-31
- **Statut** : Accepté
- **Remplace** : aucun (premier ADR)

## Contexte

Any2MD est distribué sur Linux, où la version de Python dépend de celle d'Ubuntu. Les versions LTS d'Ubuntu
fournissent :

| Ubuntu LTS | Python fourni | Statut |
|------------|--------------|--------|
| 20.04 | 3.8 | Trop ancien (fin de support standard mai 2025) |
| **22.04** | **3.10** | **Avant-dernière LTS — plancher retenu** |
| 24.04 | 3.12 | Dernière LTS |
| 26.04 | ? | Prochaine LTS (avril 2026) |

Monter le plancher à Python 3.12 exclurait les utilisateurs d'Ubuntu 22.04 LTS, encore.supportée jusqu'en 2027.

## Décision

Le plancher Python de l'application est **3.10**, correspondant à **Ubuntu 22.04 LTS** (avant-dernière LTS).

- `pyproject.toml` : `requires-python = ">=3.10"`
- `install/install.sh` : vérification `sys.version_info >= (3, 10)`
- Documentation utilisateur : « Python 3.10 ou plus »

Les **outils de développement** (`tools/documenter.py`, `tools/check.sh`) exigent **Python 3.11+** : ils utilisent
`tomllib` (stdlib 3.11+). Ce découplage est assumé : les contributeurs développent sur une version récente, les
utilisateurs restent sur le plancher 3.10.

Un **garde-fou CI** (`tests/test_pyproject.py`) vérifie que `requires-python` ne dérive pas au-delà de 3.10.

## Conséquences

| Composant | Version Python | Justification |
|-----------|---------------|---------------|
| Application (`any2md/`) | 3.10+ | Plancher Ubuntu 22.04 LTS |
| Installateur (`install.sh`) | 3.10+ | Aligné sur l'application |
| Extension Nautilus | Python système | Dépend d'Ubuntu (22.04 → 3.10, 24.04 → 3.12) |
| Outils dev (`tools/`) | 3.11+ | `tomllib` requis, sans impact utilisateur |
| CI (Baguette) | 3.11+ | Via `.venv` de développement |

**Révision** : à reconsidérer lors de la sortie d'Ubuntu 26.04 LTS (avril 2026), quand 22.04 deviendra l'avant-avant-
dernière LTS. À cette date, monter le plancher à 3.12 (Ubuntu 24.04) sera envisageable.
