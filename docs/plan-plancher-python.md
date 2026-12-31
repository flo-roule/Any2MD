# Plan — Ancrer le plancher Python 3.10 (Ubuntu 22.04 LTS)

> Décision : le plancher Python reste à **3.10**, version fournie par **Ubuntu 22.04 LTS** (avant-dernière LTS).
> Dernière LTS : Ubuntu 24.04 (Python 3.12). Prochaine LTS : Ubuntu 26.04.

---

## Lot 1 — Documenter le choix (ADR)

**Objectif** : tracer la décision d'architecture dans un ADR daté.

**Fichier à créer** : `docs/architecture/adr-0001-plancher-python.md`

**Contenu** :
- Contexte : pourquoi 3.10 et pas 3.12
- Décision : plancher = Python 3.10 = Ubuntu 22.04 LTS
- Conséquences : outils dev en 3.11+, application en 3.10+
- Date et statut

**Validation** : le fichier existe, est daté, et référence les versions Ubuntu LTS.

**Effort** : 0.5h

---

## Lot 2 — Garde-fou CI

**Objectif** : empêcher une montée accidentelle du plancher Python.

**Fichier à créer** : `tests/test_pyproject.py`

**Critères testables** :

| ID | Critère | Test |
|----|---------|------|
| 2.1 | `requires-python` dans `pyproject.toml` ne dépasse pas `>=3.10` | Test unittest qui parse le TOML et compare |
| 2.2 | Message d'erreur explicite si dépassement | Assertion avec message clair |

**Cas limites** :
- Format `>=3.10` (attendu)
- Format `>=3.10,<4.0` (acceptable)
- Format `~=3.10` (acceptable)
- Format `>=3.12` (doit échouer)

**Validation** : `python -m pytest tests/test_pyproject.py -v` → vert.

**Effort** : 0.5h

---

## Hors scope

- Monter le plancher à 3.12 (décision contraire)
- Modifier `tools/check.sh` (déjà en 3.11+ pour les outils dev, c'est voulu)
- Modifier `install/install.sh` (déjà en 3.10+)
