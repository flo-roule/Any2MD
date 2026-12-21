# Plan d'Implémentation — Any2MD

> Découpage en lots avec critères d'acceptation testables.

---

## Vue d'ensemble

| Lot | Objectif | Priorité | Effort | Dépendances | Statut |
|-----|----------|----------|--------|-------------|--------|
| [1](#lot-1--fondations) | Structure + CLI basique | P0 | 2j | — | ✅ |
| [2](#lot-2--convertisseurs) | Moteurs de conversion | P0 | 3j | Lot 1 | ✅ |
| [3](#lot-3--intégration-linux) | Menu contextuel Nautilus | P0 | 1j | Lot 2 | ✅ |
| [3b](#lot-3b--entrée-top-level) | Entrée top-level « Convertir en MD » (extension Nautilus) | P0 | 1j | Lot 3 | ✅ |
| [3c](#lot-3c--progression-visuelle) | Fenêtre de progression zenity + Annuler | P1 | 1j | Lot 3b | ✅ |
| Lot UX | Fin du faux « Conversion réussie » (code retour 3) | P1 | 0.5j | Lot 3c | ✅ |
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

**Objectif** : Implémenter la conversion effective : MarkItDown (prioritaire, dépendance validée par l'utilisateur), conversions **maison en stdlib** de secours pour les formats simples (TXT/MD, CSV, JSON, HTML), placeholder explicite pour les formats non convertissables, et une factory en **chaîne de responsabilité** (essais successifs).

### Fichiers à créer/modifier

```
any2md/
├── converters/
│   ├── __init__.py         # Factory : get_converters(format) -> liste ordonnée
│   ├── base.py             # BaseConverter (ABC) + ConversionError
│   ├── markitdown_conv.py  # Convertisseur MarkItDown (prioritaire)
│   └── fallback.py         # Conversions maison stdlib + placeholder
├── cli.py                  # Modifié : chaîne de conversion, -o/-f fonctionnels
tests/
├── converters/
│   ├── __init__.py
│   ├── test_base.py
│   ├── test_markitdown.py
│   └── test_fallback.py
├── fixtures/
│   ├── sample.txt, sample.md, sample.csv, sample.json, sample.html, sample.docx
└── integration/
    └── test_conversion.py
```

### Tâches

- [x] Créer `BaseConverter` (ABC) : `can_handle()`, `convert()`, exception `ConversionError`
- [x] Implémenter `MarkItDownConverter` (import paresseux : `can_handle` retourne False si markitdown non importable)
- [x] Implémenter `FallbackConverter` avec conversions maison stdlib :
  - TXT/MD → copie du contenu (Markdown valide tel quel)
  - CSV → table Markdown (module `csv`, échappement des `|`)
  - JSON → arborescence Markdown (clés en gras, puces, indentation)
  - HTML simple → Markdown via `html.parser` (titres, paragraphes, listes, gras/italique, liens ; scripts/styles ignorés)
  - autres formats → placeholder explicite (nom, format, raison)
- [x] Factory `get_converters(format)` : liste ordonnée des convertisseurs capables (MarkItDown d'abord, Fallback en dernier, toujours capable)
- [x] Modifier `cli.py` : essaie les convertisseurs dans l'ordre jusqu'au succès ; `-o` et `-f` fonctionnels (fin de l'avertissement « options ignorées ») ; **refus d'écraser** la sortie existante sans `-f` (message + code 1) — comportement validé par l'utilisateur
- [x] Remplacer les tests du Lot 1 devenus obsolètes (« Conversion non encore implémentée », avertissement -o/-f) par des tests du nouveau comportement — **validation utilisateur obtenue** ; tous les autres tests du Lot 1 inchangés
- [x] Tests unitaires (TDD) + fixtures + tests d'intégration

### Critères d'acceptation

| ID | Critère | Test de validation |
|----|---------|-------------------|
| 2.1 | Conversion .txt → .md | contenu identique à la source |
| 2.2 | Conversion .docx → .md via MarkItDown | fichier .md créé avec contenu non vide |
| 2.3 | Format inconnu → placeholder | .md créé avec note explicite (nom + format) |
| 2.4 | .csv → table Markdown | en-têtes et lignes présents, `|` échappés |
| 2.5 | .json → arborescence Markdown | clés et valeurs présentes, structure à puces |
| 2.6 | .html simple → Markdown | titres (#), paragraphes, listes convertis |
| 2.7 | MarkItDown en échec (mock) | bascule sur le fallback maison, code 0 |
| 2.8 | markitdown non importable (mock) | `can_handle` False, la chaîne fonctionne sans lui |
| 2.9 | Sortie existante sans -f | refus : message + code 1, fichier intact ; avec -f : écrasé |
| 2.10 | -o personnalisé | fichier écrit au chemin demandé |
| 2.11 | Tests unitaires | `pytest tests/ -v` → 100 % pass, couverture converters/ > 85 % |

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

- [x] Tous les critères d'acceptation validés
- [x] Tests > 85% couverture sur converters/ (98–100 % constaté, 196 tests)
- [x] Gestion d'erreurs avec exceptions personnalisées
- [x] Commit : `feat: ajouter convertisseurs MarkItDown et conversions maison`

> Revue à froid effectuée (refus initial puis corrections) : lien HTML non fermé (perte de contenu), formatage dans les liens, `<a>` sans href, `<script>` non fermé, markitdown corrompu (import autre qu'ImportError), destruction de source via hardlink — tous corrigés avec tests de non-régression. Choix tranchés avec l'utilisateur : tests Lot 1 obsolètes remplacés (3 tests), refus d'écraser sans `-f`, pas de sanitisation HTML dans les cellules (usage local), limites « HTML simple » documentées. `markitdown>=0.1,<0.2` déclaré dans pyproject.toml.

---

## Lot 3 — Intégration Linux

> **Remplacé par le Lot 3b** pour le menu contextuel : l'option « Convertir en MD » est désormais une extension Nautilus en top-level (plus dans le sous-menu « Scripts »). L'installateur 3b migre les installations du Lot 3 (suppression de l'ancien script). Les éléments ci-dessous décrivent l'état du Lot 3 à sa validation.

**Objectif** : Ajouter l'option "Convertir en MD" dans le menu contextuel de Nautilus.

### Fichiers à créer

```
install/
├── install.sh              # Installateur Linux/macOS
└── nautilus/
    └── Convertir-en-MD     # Script Nautilus
```

### Tâches

- [x] Créer le script Nautilus `Convertir-en-MD`
- [x] Créer l'installateur `install.sh`
- [x] Gérer la détection OS dans l'installateur
- [x] Installer dans `~/.local/share/nautilus/scripts/`
- [x] Créer le lanceur dans `~/.local/bin/`
- [x] Tester sur Ubuntu 22.04/24.04
- [x] Documenter dans utilisateur.md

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

- [x] Installateur idempotent (peut être relancé)
- [x] Documentation utilisateur à jour
- [x] Commit : `feat: ajouter intégration Nautilus et installateur Linux`
- [ ] **Validation visuelle RESTE À FAIRE par l'utilisateur** : installation réelle (`./install/install.sh`) puis clic droit dans Nautilus → Scripts → Convertir-en-MD (critères 3.1/3.2 graphiques). Tout le reste est validé automatiquement en faux HOME (232 tests).

> Revue à froid SÉCURITÉ effectuée (profil puissant) : refus initial puis contre-revue APPROUVÉE. Correctifs : séparateur `--` dans le script Nautilus (faux succès sur fichiers nommés `--help`), HOME canonisé + absolu requis (bypass `/.` fermé), refus d'écraser un lanceur étranger, purge du venv à la réinstallation, avertissements de comportement destructif alignés dans la doc. 19 tests de sécurité ajoutés (injection, gardes HOME, symlinks, TTY). 3 mineurs de contre-revue corrigés par l'agent principal (HOME relatif refusé + test, commentaire de garde honnête, limite symlinks intermédiaires documentée). Limite connue : un répertoire intermédiaire symlinké est traversé par rm -rf (documenté dans install.sh).

---

## Lot 3b — Entrée top-level « Convertir en MD »

**Objectif** : remplacer le script du sous-menu « Scripts » par une **extension Nautilus Python** affichant « Convertir en MD » directement dans le menu contextuel (décision utilisateur validée). Prérequis système : `python3-nautilus` (installation `sudo apt` par l'utilisateur).

### Changements

- [x] Créer `install/nautilus-python/any2md.py` (item top-level, filtrage fichiers réguliers locaux, multi-sélection, callback `any2md -- <chemin>` sans shell, notification zenity optionnelle)
- [x] `install.sh` : installe l'extension dans `~/.local/share/nautilus-python/extensions/`, avertit si `python3-nautilus` absent (sans échec), `--uninstall` la retire
- [x] Supprimer `install/nautilus/Convertir-en-MD` (validé utilisateur) et ses références (install.sh, tests, docs)
- [x] Tests : extension chargée avec `gi`/Nautilus mockés (label, filtrage, argv intacts sur noms piégeux), installateur mis à jour, test slow adapté
- [x] Docs alignées (utilisateur, technique, diagrammes, README)
- [ ] **Validation visuelle RESTE À FAIRE par l'utilisateur** : `./install/install.sh`, `nautilus -q`, clic droit → « Convertir en MD » visible hors sous-menu (`python3-nautilus` déjà présent sur sa machine)

> Revue à froid (profil puissant) : refus initial (freeze UI Nautilus, UnicodeDecodeError non gérée, absence de migration de l'ancien script) puis corrections et **contre-revue APPROUVÉE « fusionnable une fois commité »**. Correctifs : travail déporté en thread daemon avec timeout 300 s (handler retourne en ~1 ms), `errors="replace"` + ValueError attrapé, migration chirurgicale de l'ancien script Lot 3 à l'install et au uninstall, `get_background_items`, détection multi-python. 259 tests verts, test slow réel vert. Mineurs acceptés en suivi : double-clic → 2 threads (fausse notif d'erreur), thread daemon interrompu si Nautilus quitte. Limite documentée : Nautilus 43+ requis (Ubuntu 22.04 non supporté pour l'extension).

---

## Lot 3c — Progression visuelle (branche feat/progression-visuelle)

**Objectif** : pendant la conversion, afficher une **fenêtre zenity** avec barre animée, texte « Conversion de « nom » (i/n) » et **bouton Annuler** (décision utilisateur validée). Pas de pourcentage réel (any2md n'expose pas de progression interne). Repli silencieux si zenity absent. Corrige au passage le mineur « double-clic » du Lot 3b (verrou anti-concurrence).

- [x] Pilotage `zenity --progress --pulsate` via stdin depuis le thread (jamais le handler Nautilus), lignes `# …` par fichier, fermeture en fin de lot
- [x] Bouton Annuler : any2md passe à `Popen` (kill possible), surveillance du zenity, arrêt du lot + notification « annulée », timeout 300 s préservé
- [x] Verrou anti-concurrence (double-clic)
- [x] Tests à mocks + stub zenity réel (JAMAIS le vrai zenity : validation visuelle par l'utilisateur)
- [x] install.sh : mention indicative zenity ; docs alignées
- [ ] **Validation visuelle RESTE À FAIRE par l'utilisateur** : fenêtre réelle + clic Annuler

> Revue à froid (profil puissant) : refus initial (zombie zenity, verrou coincé si `thread.start()` échoue, stdin non borné, petits-enfants survivants à l'Annuler, injection newline, exception silencieuse) puis corrections et **contre-revue APPROUVÉE pour commit/PR**. Durcissements : `wait()` après kill, try/except autour de `start()`, stdin non-bloquant avec abandon gracieux, `start_new_session` + `killpg` (tout le groupe tué), label assaini, filet `except Exception/BaseException` avec **mécanisme anti-zombie** (`_PROCESSUS_EN_COURS` tué et réapté dans le filet — arbitrage agent principal après observation d'un zombie sur la session utilisateur). Correctif S19 appliqué par l'agent principal (`Thread.start()` du refus « déjà en cours » protégé). 280 tests verts, zéro lancement du vrai zenity pendant les tests (shim auditeur). Limite documentée : faux timeout si un petit-enfant hérite des pipes (préexistant, S10).

---

## Lot UX — Fin du faux « Conversion réussie » (branche fix/faux-succes-placeholder)

**Objectif** : quand le fallback produit un **placeholder**, ne plus afficher « Conversion réussie » (code 0) mais un message « Conversion non disponible » + **nouveau code retour 3** (décision utilisateur validée). Placeholder conservé (informatif). Extension Nautilus non modifiée dans ce lot ; avec le Lot 3c désormais mergé (PR #2), elle notifiera l'échec avec le message stderr (code != 0).

- [x] `ConversionError` gagne `placeholder: bool = False` ; fallback lève après écriture du placeholder
- [x] CLI : code `EXIT_UNAVAILABLE = 3` + message stderr dédié, plus de faux succès
- [x] Tests réécrits (listés dans le commit) + nouveaux tests du code 3
- [x] Docs alignées ; **effet de bord contrat** : scripts voyant désormais 3 au lieu de 0 pour un placeholder

> Revue à froid : **APPROUVÉ du premier coup**. Logique de chaîne vérifiée y compris cas tordus (placeholder ne masque jamais une vraie conversion) ; preuve empirique que les tests réécrits corrigaient un vrai faux-succès (ancienne suite : 11 échecs tous dans le chemin placeholder) sans masquer de régression. 262 tests verts. Remarque mineure acceptée : le détail de l'erreur markitdown n'apparaît plus dans le message code 3. L'extension Nautilus remontera « Conversion non disponible » sans modification (code != 0).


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
