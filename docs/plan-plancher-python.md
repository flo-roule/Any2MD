# Plan — Ancrer le plancher Python 3.10 (Ubuntu 22.04 LTS)

> Décision : le plancher Python reste à **3.10**, version fournie par **Ubuntu 22.04 LTS** (avant-dernière LTS).
> Dernière LTS : Ubuntu 24.04 (Python 3.12). Prochaine LTS : Ubuntu 26.04.

**Statut** : ✅ Réalisé (2024-12-31)

---

## Lot 1 — Documenter le choix (ADR) ✅

**Fichier créé** : [`docs/architecture/adr-0001-plancher-python.md`](architecture/adr-0001-plancher-python.md)

ADR daté traçant la décision : plancher Python 3.10 = Ubuntu 22.04 LTS, outils dev en 3.11+.

**Commit** : `839cf96`

---

## Lot 2 — Garde-fou CI ✅

**Fichier créé** : [`tests/test_pyproject.py`](../../tests/test_pyproject.py)

| ID | Critère | Statut |
|----|---------|--------|
| 2.1 | `requires-python` ne dépasse pas `>=3.10` | ✅ Test vert |
| 2.2 | Message d'erreur explicite si dépassement | ✅ Assertion documentée |
| 2.3 | Plancher reste au moins 3.10 (cohérence doc) | ✅ Test vert |

**Validation** : `python3 -m pytest tests/test_pyproject.py -v` → 2 passed.

**Commit** : `72a5c94`

---

## Hors scope

- Monter le plancher à 3.12 (décision contraire)
- Modifier `tools/check.sh` (déjà en 3.11+ pour les outils dev, c'est voulu)
- Modifier `install/install.sh` (déjà en 3.10+)

## Note

Test préexistant en échec sur cette machine (environnement) : 
`tests/install/test_install.py::test_installation_recommande_zenity_si_absent` 
— « python3 introuvable dans le PATH » quand le PATH est restreint pour simuler l'absence de zenity. 
Sans lien avec ce plan ; à investiguer séparément.
