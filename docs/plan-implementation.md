# Plan d'Implémentation — Any2MD

> Découpage en lots avec critères d'acceptation testables.

---

## Vue d'ensemble

| Lot | Objectif | Priorité | Effort | Dépendances | Statut |
|-----|----------|----------|--------|-------------|--------|
| [1](#lot-1--fondations) | Structure + CLI basique | P0 | 2j | — | ✅ |
| [2](#lot-2--convertisseurs) | Moteurs de conversion | P0 | 3j | Lot 1 | ⬜ |
| [3](#lot-3--intégration-linux) | Menu contextuel Nautilus | P0 | 1j | Lot 2 | ⬜ |
| [4](#lot-4--windows) | Support Windows | P1 | 2j | Lot 3 | ⬜ |
| [5](#lot-5--macos) | Support macOS | P1 | 2j | Lot 4 | ⬜ |
| [6](#lot-6--pandoc-et-quality) | Pandoc + CI + Polish | P2 | 3j | Lot 5 | ⬜ |

**Légende** : ⬜ À faire | 🔄 En cours | ✅ Terminé | ❌ Bloqué

---

## Lot 1 — Fondations

**Objectif** : Mettre en place la structure du projet et un CLI fonctionnel qui détecte les formats.

### Fichiers à créer

```
Any2MD/
├── any2md/
│   ├── __init__.py
│   ├── cli.py              # Point d'entrée
│   ├── detector.py         # Détection de format
│   └── __main__.py         # Pour python -m any2md
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   └── test_detector.py
├── pyproject.toml
├── requirements.txt
├── .gitignore
└── README.md
```

### Tâches

- [ ] Initialiser la structure de répertoires
- [ ] Créer `pyproject.toml` avec métadonnées du projet
- [ ] Implémenter `FileFormat` (enum) dans `detector.py`
- [ ] Implémenter `detect_format()` avec mapping extensions
- [ ] Implémenter `cli.py` basique (parse args, appelle detector)
- [ ] Écrire les tests pour `detector.py` (TDD)
- [ ] Configurer `.gitignore` (venv, __pycache__, *.egg-info)

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 1.1 | `any2md --help` affiche l'aide | `python -m any2md --help` retourne 0 |
| 1.2 | `any2md fichier.docx` détecte DOCX | Sortie contient "Format détecté : docx" |
| 1.3 | `any2md fichier.xyz` détecte UNKNOWN | Sortie contient "Format détecté : unknown" |
| 1.4 | `any2md inexistant.txt` retourne erreur | Code retour 5, message "Erreur : fichier introuvable : <chemin>" sur stderr |
| 1.5 | Tests unitaires passent | `pytest tests/test_detector.py -v` → 100% pass |

### Commandes de validation

```bash
# Installation en mode dev
pip install -e .

# Tests
pytest tests/ -v

# Vérification manuelle
python -m any2md --help
python -m any2md test.docx  # Doit détecter DOCX
python -m any2md test.unknown  # Doit détecter UNKNOWN
```

### definition of Done

- [x] Tous les critères d'acceptation validés
- [x] Tests unitaires > 90% couverture sur detector.py (100 % constaté, 114 tests)
- [x] Code formaté (black) et linté (ruff)
- [x] Commit atomique : `feat: initialiser structure projet et détecteur de format`

> Revue à froid effectuée : bug « répertoire accepté » corrigé (validation `is_file()`), test de casse resserré, limites documentées. Messages conservés avec typographie française (espace avant « : »), critères ci-dessus alignés en conséquence.

---

## Lot 2 — Convertisseurs

**Objectif** : Implémenter les moteurs de conversion (MarkItDown, Fallback) et la factory.

### Fichiers à créer/modifier

```
any2md/
├── converters/
│   ├── __init__.py         # Factory
│   ├── base.py             # Classe abstraite
│   ├── markitdown_conv.py  # Convertisseur MarkItDown
│   └── fallback.py         # Convertisseur de secours
├── cli.py                  # Modifier pour utiliser converters
tests/
├── converters/
│   ├── __init__.py
│   ├── test_base.py
│   ├── test_markitdown.py
│   └── test_fallback.py
├── fixtures/
│   ├── sample.txt
│   ├── sample.md
│   └── sample.docx
└── integration/
    └── test_conversion.py
```

### Tâches

- [ ] Créer `BaseConverter` (ABC) avec `can_handle()` et `convert()`
- [ ] Implémenter `FallbackConverter` (copie texte, placeholder sinon)
- [ ] Implémenter `MarkItDownConverter`
- [ ] Créer la factory `get_converter()` dans `__init__.py`
- [ ] Modifier `cli.py` pour utiliser la factory
- [ ] Écrire les tests unitaires (TDD)
- [ ] Créer les fixtures de test
- [ ] Tests d'intégration avec vrais fichiers

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 2.1 | Conversion .txt → .md (copie) | `any2md sample.txt` crée `sample.md` identique |
| 2.2 | Conversion .docx → .md | `any2md sample.docx` crée `sample.md` avec contenu |
| 2.3 | Format inconnu → placeholder | `any2md sample.xyz` crée `sample.md` avec note |
| 2.4 | Factory retourne bon convertisseur | `get_converter(DOCX)` → MarkItDownConverter |
| 2.5 | Factory fallback si aucun ne gère | `get_converter(UNKNOWN)` → FallbackConverter |
| 2.6 | Erreur si MarkItDown échoue | Mock MarkItDown en échec → Fallback utilisé |
| 2.7 | Tests unitaires passent | `pytest tests/converters/ -v` → 100% pass |

### Commandes de validation

```bash
# Installer MarkItDown
pip install markitdown[all]

# Tests unitaires
pytest tests/converters/ -v

# Test manuel avec fichier texte
echo "# Hello" > /tmp/test.txt
python -m any2md /tmp/test.txt
cat /tmp/test.md  # Doit contenir "# Hello"

# Test manuel avec DOCX (si fixture disponible)
python -m any2md tests/fixtures/sample.docx
```

### Definition of Done

- [ ] Tous les critères d'acceptation validés
- [ ] Tests > 85% couverture sur converters/
- [ ] Gestion d'erreurs avec exceptions personnalisées
- [ ] Commit : `feat: ajouter convertisseurs MarkItDown et Fallback`

---

## Lot 3 — Intégration Linux

**Objectif** : Ajouter l'option "Convertir en MD" dans le menu contextuel de Nautilus.

### Fichiers à créer

```
install/
├── install.sh              # Installateur Linux/macOS
└── nautilus/
    └── Convertir-en-MD     # Script Nautilus
```

### Tâches

- [ ] Créer le script Nautilus `Convertir-en-MD`
- [ ] Créer l'installateur `install.sh`
- [ ] Gérer la détection OS dans l'installateur
- [ ] Installer dans `~/.local/share/nautilus/scripts/`
- [ ] Créer le lanceur dans `~/.local/bin/`
- [ ] Tester sur Ubuntu 22.04/24.04
- [ ] Documenter dans utilisateur.md

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 3.1 | Script apparaît dans Nautilus | Clic droit → Scripts → "Convertir-en-MD" visible |
| 3.2 | Conversion via menu contextuel | Clic sur .txt → .md créé dans même dossier |
| 3.3 | Installateur fonctionne | `./install.sh` s'exécute sans erreur |
| 3.4 | Désinstallation propre | Script de désinstallation suppress tout |
| 3.5 | Fonctionne avec chemins espaces | Fichier "mon fichier.txt" → converti correctement |

### Commandes de validation

```bash
# Installation
chmod +x install/install.sh
./install.sh

# Vérification
ls ~/.local/share/nautilus/scripts/Convertir-en-MD
which any2md

# Test manuel
# 1. Créer un fichier test
 echo "Test" > ~/test.txt
# 2. Clic droit dans Nautilus → Scripts → Convertir-en-MD
# 3. Vérifier ~/test.md existe

# Redémarrer Nautilus si nécessaire
nautilus -q
```

### Definition of Done

- [ ] Menu contextuel fonctionnel sur Ubuntu 22.04+
- [ ] Installateur idempotent (peut être relancé)
- [ ] Documentation utilisateur à jour
- [ ] Commit : `feat: ajouter intégration Nautilus et installateur Linux`

---

## Lot 4 — Windows

**Objectif** : Porter Any2MD sur Windows avec menu contextuel via Registry.

### Fichiers à créer

```
install/
├── install.ps1             # Installateur PowerShell
└── windows/
    ├── add-context-menu.reg
    └── remove-context-menu.reg
```

### Tâches

- [ ] Adapter `cli.py` pour les chemins Windows
- [ ] Créer `install.ps1` (équivalent PowerShell)
- [ ] Créer les fichiers .reg pour le menu contextuel
- [ ] Créer le wrapper `any2md.bat`
- [ ] Gérer les permissions administrateur
- [ ] Tester sur Windows 10 et 11
- [ ] Documenter dans utilisateur.md

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 4.1 | Option dans menu contextuel | Clic droit → "Convertir en MD" visible |
| 4.2 | Conversion via menu | Clic sur .docx → .md créé |
| 4.3 | Installateur PowerShell | `.\install.ps1` fonctionne en admin |
| 4.4 | Chemins avec espaces | `C:\Users\Test\Mon Fichier.docx` → converti |
| 4.5 | Désinstallation | `remove-context-menu.reg` supprime l'entrée |

### Commandes de validation

```powershell
# Installation (PowerShell admin)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
.\install\install.ps1

# Vérification
Get-Item "HKCR:\*\shell\Any2MD"
where any2md

# Test manuel
# 1. Créer un fichier test sur le Bureau
# 2. Clic droit → Convertir en MD
# 3. Vérifier le .md créé
```

### Definition of Done

- [ ] Menu contextuel fonctionnel sur Windows 10/11
- [ ] Installateur gère les droits admin
- [ ] Documentation utilisateur à jour
- [ ] Commit : `feat: ajouter support Windows avec menu contextuel Registry`

---

## Lot 5 — macOS

**Objectif** : Porter Any2MD sur macOS avec Quick Action Automator.

### Fichiers à créer

```
install/
├── macos/
│   ├── ConvertirEnMD.workflow/   # Workflow Automator
│   │   └── Contents/
│   │       ├── Info.plist
│   │       └── document.wflow
│   └── create-workflow.applescript
└── uninstall.sh                   # Script de désinstallation universel
```

### Tâches

- [ ] Adapter `install.sh` pour macOS
- [ ] Créer le workflow Automator
- [ ] Script AppleScript pour installation automatisée
- [ ] Gérer les chemins macOS (`/usr/local/bin`)
- [ ] Tester sur macOS 12+ (Monterey)
- [ ] Documenter dans utilisateur.md

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 5.1 | Quick Action dans Finder | Clic droit → Quick Actions → "Convertir en MD" |
| 5.2 | Conversion via Quick Action | Fichier .docx → .md créé |
| 5.3 | Installateur macOS | `./install.sh` détecte Darwin et configure |
| 5.4 | Workflow dans Services | Visible dans ~/Library/Services/ |
| 5.5 | Compatible macOS 12+ | Testé sur Monterey, Ventura, Sonoma |

### Commandes de validation

```bash
# Installation
chmod +x install/install.sh
./install.sh

# Vérification
ls ~/Library/Services/
which any2md

# Test manuel
# 1. Clic droit sur un fichier dans Finder
# 2. Quick Actions → Convertir en MD
# 3. Vérifier le .md créé
```

### Definition of Done

- [ ] Quick Action fonctionnelle sur macOS 12+
- [ ] Installateur universel Linux/macOS
- [ ] Documentation utilisateur à jour
- [ ] Commit : `feat: ajouter support macOS avec Automator Quick Action`

---

## Lot 6 — Pandoc et Qualité

**Objectif** : Ajouter le support Pandoc, mettre en place la CI et finaliser.

### Fichiers à créer/modifier

```
any2md/
└── converters/
    └── pandoc_conv.py      # Nouveau convertisseur

.github/
└── workflows/
    └── tests.yml           # CI multi-OS

tests/
└── converters/
    └── test_pandoc.py
```

### Tâches

- [ ] Implémenter `PandocConverter`
- [ ] Mapper formats Any2MD → formats Pandoc
- [ ] Détecter si pandoc est installé
- [ ] Ajouter pandoc dans la chaîne de convertisseurs
- [ ] Configurer GitHub Actions (Linux, Windows, macOS)
- [ ] Ajouter badges dans README
- [ ] Tests d'intégration multi-OS
- [ ] Revue de code et documentation finale

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 6.1 | Conversion LaTeX → MD | `any2md document.tex` → Markdown correct |
| 6.2 | Conversion RST → MD | `any2md doc.rst` → Markdown correct |
| 6.3 | Pandoc absent → fallback | Sans pandoc installé → MarkItDown ou Fallback |
| 6.4 | CI passe sur 3 OS | GitHub Actions vert sur ubuntu, windows, macos |
| 6.5 | Couverture > 80% | `pytest --cov` → > 80% |

### Commandes de validation

```bash
# Installer pandoc
sudo apt install pandoc  # Linux
brew install pandoc      # macOS
choco install pandoc     # Windows

# Tests
pytest tests/ -v --cov=any2md

# Test LaTeX
echo "\section{Hello}" > /tmp/test.tex
python -m any2md /tmp/test.tex
cat /tmp/test.md  # Doit contenir "## Hello"

# Vérifier CI
# Push sur GitHub → Actions → Tous les jobs verts
```

### Definition of Done

- [ ] Pandoc intégré et fonctionnel
- [ ] CI multi-OS configurée et verte
- [ ] Couverture de tests > 80%
- [ ] Documentation complète et à jour
- [ ] Commit : `feat: ajouter support Pandoc et CI multi-OS`

---

## Résumé des commits attendus

| Lot | Message de commit |
|-----|-------------------|
| 1 | `feat: initialiser structure projet et détecteur de format` |
| 2 | `feat: ajouter convertisseurs MarkItDown et Fallback` |
| 3 | `feat: ajouter intégration Nautilus et installateur Linux` |
| 4 | `feat: ajouter support Windows avec menu contextuel Registry` |
| 5 | `feat: ajouter support macOS avec Automator Quick Action` |
| 6 | `feat: ajouter support Pandoc et CI multi-OS` |

---

## Risques et mitigation

| Risque | Probabilité | Impact | Mitigation |
|--------|-------------|--------|------------|
| MarkItDown ne supporte pas un format | Moyenne | Élevé | Fallback + Pandoc en secours |
| Registry Windows nécessite admin | Élevée | Moyen | Documentation claire, script élévation |
| Automator complexe à automatiser | Moyenne | Moyen | Guide manuel + script AppleScript |
| Pandoc non installé par défaut | Élevée | Faible | Détection + message d'installation |
| Chemins avec espaces/caractères spéciaux | Moyenne | Élevé | Tests systématiques, quoting correct |

---

## Notes de version

### Version 0.1.0 (MVP)
- Lots 1, 2, 3
- Linux uniquement
- MarkItDown + Fallback

### Version 0.2.0
- Lots 4, 5
- Multi-plateforme complet

### Version 0.3.0
- Lot 6
- Pandoc + CI + Polish

### Version 1.0.0
- Tous les lots validés
- Documentation complète
- Prêt pour publication

---

*Document généré le 2026-02-16 — Version 0.1.0*
