# Documentation Technique — Any2MD

> Convertisseur universel de fichiers vers Markdown, multi-plateforme.

---

## Table des matières

1. [Vue d'ensemble](#vue-densemble)
2. [Architecture](#architecture)
3. [Composants](#composants)
4. [Flux de conversion](#flux-de-conversion)
5. [API interne](#api-interne)
6. [Intégration OS](#intégration-os)
7. [Gestion des erreurs](#gestion-des-erreurs)
8. [Tests](#tests)
9. [Contribution](#contribution)

---

## Vue d'ensemble

Any2MD est un outil en ligne de commande (CLI) écrit en Python qui convertit divers formats de fichiers en Markdown. Il s'intègre nativement dans les gestionnaires de fichiers des trois principaux systèmes d'exploitation.

### Caractéristiques

- **Multi-plateforme** : Linux, Windows, macOS
- **Multi-moteurs** : MarkItDown (principal), Pandoc (technique), Fallback (secours)
- **Détection automatique** : Identification du format par extension et MIME type
- **Extensible** : Architecture par convertisseurs enfichables

---

## Architecture

### Diagramme de composants

```mermaid
graph TB
    subgraph Utilisateur
        A[Clic droit fichier] --> B{OS ?}
    end

    subgraph "Intégration OS"
        B -->|Linux| C[Extension Nautilus Python]
        B -->|Windows| D[Registry Context Menu]
        B -->|macOS| E[Automator Quick Action]
    end

    subgraph "CLI Any2MD"
        C --> F[any2md CLI]
        D --> F
        E --> F
        F --> G[Détecteur de format]
        G --> H{Format ?}
    end

    subgraph "Moteurs de conversion"
        H -->|Office/PDF/HTML| I[MarkItDown]
        H -->|LaTeX/RST/Tech| J[Pandoc]
        H -->|Inconnu| K[Fallback]
    end

    subgraph "Sortie"
        I --> L[Fichier .md]
        J --> L
        K --> L
    end
```

### Diagramme de classes

```mermaid
classDiagram
    class BaseConverter {
        <<abstract>>
        +can_handle(format) bool
        +convert(input, output) str
    }

    class MarkItDownConverter {
        +SUPPORTED: Set~FileFormat~
        +can_handle(format) bool
        +convert(input, output) str
    }

    class PandocConverter {
        +SUPPORTED: Set~FileFormat~
        +PANDOC_FORMAT_MAP: Dict
        +can_handle(format) bool
        +convert(input, output) str
        -_detect_format(path) FileFormat
    }

    class FallbackConverter {
        +can_handle(format) bool
        +convert(input, output) str
    }

    class FileFormat {
        <<enumeration>>
        DOCX
        DOC
        ODT
        PPTX
        XLSX
        PDF
        HTML
        LATEX
        RST
        CSV
        JSON
        IMAGE
        AUDIO
        UNKNOWN
    }

    class Detector {
        +detect_format(path) FileFormat
        +EXTENSION_MAP: Dict
    }

    class ConverterFactory {
        +get_converter(format) BaseConverter
        -_converters: List~BaseConverter~
    }

    BaseConverter <|-- MarkItDownConverter
    BaseConverter <|-- PandocConverter
    BaseConverter <|-- FallbackConverter
    ConverterFactory --> BaseConverter : utilise
    Detector --> FileFormat : retourne
    ConverterFactory --> Detector : consulte
```

### Structure des répertoires

```mermaid
graph LR
    A[Any2MD/] --> B[any2md/]
    A --> C[install/]
    A --> D[docs/]
    A --> E[tests/]

    B --> B1[__init__.py]
    B --> B2[cli.py]
    B --> B3[detector.py]
    B --> B4[config.py]
    B --> B5[utils.py]
    B --> B6[converters/]

    B6 --> B6a[__init__.py]
    B6 --> B6b[base.py]
    B6 --> B6c[markitdown_conv.py]
    B6 --> B6d[pandoc_conv.py]
    B6 --> B6e[fallback.py]

    C --> C1[install.sh]
    C --> C2[install.ps1]
    C --> C3[nautilus-python/]
    C --> C4[windows/]
    C --> C5[macos/]

    D --> D1[technique.md]
    D --> D2[utilisateur.md]
    D --> D3[diagrammes.md]
    D --> D4[plan-implementation.md]
```

---

## Composants

### 1. CLI Principal (`any2md/cli.py`

Point d'entrée unique de l'application.

```python
# Pseudo-code simplifié
def main():
    args = parse_arguments()           # fichier, -o output, -f force
    input_path = Path(args.file)
    output_path = args.output or input_path.with_suffix('.md')

    file_format = detect_format(input_path)
    converter = get_converter(file_format)

    try:
        converter.convert(input_path, output_path)
        return 0  # Succès
    except ConversionError as e:
        logger.error(f"Échec: {e}")
        return 1  # Erreur
```

**Responsabilités :**
- Parsing des arguments
- Validation des chemins
- Orchestration de la conversion
- Gestion des codes de retour

### 2. Détecteur de format (`any2md/detector.py`

Identifie le type de fichier à convertir.

```mermaid
flowchart LR
    A[Fichier] --> B{Extension
    connue ?}
    B -->|Oui| C[Mapper vers
    FileFormat]
    B -->|Non| D{MIME type
    détectable ?}
    D -->|Oui| E[Déduction par
    MIME]
    D -->|Non| F[FileFormat.UNKNOWN]
    C --> G[FileFormat]
    E --> G
    F --> G
```

**Table de correspondance (extrait) :**

| Extension | FileFormat | Moteur prioritaire |
|-----------|------------|-------------------|
| `.docx` | `DOCX` | MarkItDown |
| `.pdf` | `PDF` | MarkItDown |
| `.html` | `HTML` | MarkItDown / Pandoc |
| `.tex` | `LATEX` | Pandoc |
| `.rst` | `RST` | Pandoc |
| `.csv` | `CSV` | MarkItDown |
| `.png` | `IMAGE` | MarkItDown |
| `.txt` | `TEXT` | Fallback (copie) |

### 3. Convertisseurs (`any2md/converters/`

#### Hiérarchie

```mermaid
flowchart TB
    subgraph "Chaîne de responsabilité"
        A[Requête conversion] --> B{MarkItDown
        peut gérer ?}
        B -->|Oui| C[MarkItDownConverter]
        B -->|Non| D{Pandoc
        peut gérer ?}
        D -->|Oui| E[PandocConverter]
        D -->|Non| F[FallbackConverter]
        C --> G[Résultat .md]
        E --> G
        F --> G
    end
```

#### MarkItDownConverter

- **Formats supportés** : DOCX, DOC, ODT, PPTX, XLSX, PDF, HTML, EPUB, CSV, JSON, XML, images, audio
- **Dépendance** : `markitdown[all]`
- **Avantages** : Très large couverture, gère le binaire Office

#### PandocConverter

- **Formats supportés** : LaTeX, RST, AsciiDoc, Org, RTF, EPUB, DOCX, HTML
- **Dépendance** : `pandoc` (binaire système)
- **Avantages** : Excellent pour les formats techniques et académiques

#### FallbackConverter

- **Comportement** :
  - Fichiers texte (`.txt`, `.md`) → copie directe
  - Autres formats → génération d'un placeholder avec métadonnées
- **Rôle** : Filet de sécurité, jamais d'échec silencieux

---

## Flux de conversion

### Diagramme de séquence

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant OS as Intégration OS
    participant CLI as any2md CLI
    participant D as Detector
    participant F as Factory
    participant C as Converter
    participant FS as Fichier .md

    U->>OS: Clic droit → "Convertir en MD"
    OS->>CLI: any2md /chemin/fichier.docx
    CLI->>D: detect_format(fichier.docx)
    D-->>CLI: FileFormat.DOCX
    CLI->>F: get_converter(DOCX)
    F-->>CLI: MarkItDownConverter
    CLI->>C: convert(input, output)
    C->>C: MarkItDown().convert(input)
    C->>FS: Écrire result.text_content
    C-->>CLI: Succès
    CLI-->>OS: Code retour 0
    OS-->>U: Notification "Conversion réussie"
```

### Diagramme d'états

```mermaid
stateDiagram-v2
    [*] --> Reception: Fichier reçu
    Reception --> Detection: Lecture extension/MIME
    Detection --> Selection: Format identifié
    Detection --> Erreur: Format inconnu

    state Selection <<fork>>
    Selection --> MarkItDown: Format Office/PDF/HTML
    Selection --> Pandoc: Format technique
    Selection --> Fallback: Format inconnu

    MarkItDown --> Succes: Conversion OK
    MarkItDown --> Echec: Erreur MarkItDown
    Pandoc --> Succes: Conversion OK
    Pandoc --> Echec: Erreur Pandoc
    Fallback --> Succes: Copie/Placeholder

    Echec --> Fallback: Tentative secours
    Fallback --> Succes: Toujours un résultat

    Succes --> [*]: Fichier .md généré
    Erreur --> [*]: Code retour 1
```

---

## API interne

### Énumération FileFormat

```python
class FileFormat(Enum):
    # Documents bureautiques
    DOCX = "docx"
    DOC = "doc"
    ODT = "odt"
    PPTX = "pptx"
    XLSX = "xlsx"
    PDF = "pdf"
    RTF = "rtf"

    # Web
    HTML = "html"
    EPUB = "epub"

    # Technique
    LATEX = "latex"
    RST = "rst"
    ASCIIDOC = "asciidoc"
    ORG = "org"

    # Données
    CSV = "csv"
    JSON = "json"
    XML = "xml"

    # Médias
    IMAGE = "image"
    AUDIO = "audio"

    # Texte
    TEXT = "text"
    MARKDOWN = "markdown"

    # Inconnu
    UNKNOWN = "unknown"
```

### Interface BaseConverter

```python
from abc import ABC, abstractmethod
from pathlib import Path
from ..detector import FileFormat

class BaseConverter(ABC):
    """Interface abstraite pour tous les convertisseurs."""

    @abstractmethod
    def can_handle(self, file_format: FileFormat) -> bool:
        """Retourne True si ce convertisseur supporte le format."""
        pass

    @abstractmethod
    def convert(self, input_path: Path, output_path: Path) -> str:
        """
        Convertit input_path vers output_path en Markdown.

        Args:
            input_path: Chemin du fichier source
            output_path: Chemin du fichier .md de sortie

        Returns:
            str: Chemin du fichier généré

        Raises:
            ConversionError: Si la conversion échoue
        """
        pass
```

### Factory

```python
# any2md/converters/__init__.py
from ..detector import FileFormat
from .markitdown_conv import MarkItDownConverter
from .pandoc_conv import PandocConverter
from .fallback import FallbackConverter

_converters: list[BaseConverter] = [
    MarkItDownConverter(),
    PandocConverter(),
    FallbackConverter(),  # Toujours en dernier
]

def get_converter(file_format: FileFormat) -> BaseConverter:
    """Retourne le premier convertisseur capable de gérer ce format."""
    for converter in _converters:
        if converter.can_handle(file_format):
            return converter
    return _converters[-1]  # Fallback garanti
```

---

## Intégration OS

### Linux — Nautilus

L'option « Convertir en MD » est fournie par une **extension Nautilus Python**
(`install/nautilus-python/any2md.py`), chargée par Nautilus via le paquet
**python3-nautilus**. Elle affiche l'item **directement dans le menu
contextuel** (niveau racine, pas dans le sous-menu « Scripts »).

```mermaid
flowchart LR
    A[Utilisateur] --> B[Clic droit
dans Nautilus]
    B --> C[Menu contextuel
niveau racine]
    C --> D[Convertir en MD
extension Nautilus Python]
    D --> E[subprocess.Popen
any2md -- chemin
sans shell]
    E --> F[Conversion]
```

**Prérequis :** le paquet `python3-nautilus` (modules `gi.repository.Nautilus`
et `gi.repository.GObject`) **et Nautilus 43+** (API 4.x). Limite assumée :
Nautilus ≤ 42 (typelib 3.0, Ubuntu 22.04) n'est **pas supporté** par
l'extension — pas de repli 3.0 (non vérifiable réellement, risque de faux
support) ; la CLI reste utilisable. Sans python3-nautilus utilisable,
Nautilus ne charge pas l'extension : l'installateur affiche un avertissement
(test indicatif sur `python3` du PATH **et** `/usr/bin/python3`, namespace
Nautilus 4.x requis) sans faire échouer l'installation (la CLI reste
utilisable). L'extension appelle `gi.require_version("Nautilus", "4.1")`
(avec repli sur `"4.0"` si 4.1 est indisponible) **avant** `from gi.repository
import Nautilus, GObject` : cela évite le PyGIWarning de gi et garantit le
chargement de la bonne version d'API (compat Nautilus 43/44 → 4.0, 45+ → 4.1).

**Installation :**
```bash
sudo apt install python3-nautilus   # prérequis du menu contextuel
mkdir -p ~/.local/share/nautilus-python/extensions
cp install/nautilus-python/any2md.py ~/.local/share/nautilus-python/extensions/
nautilus -q  # Redémarrer Nautilus
```

**Extension (`install/nautilus-python/any2md.py`, extrait) :**
```python
class Any2MDMenuProvider(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, *args):
        # Dernier argument = liste des Nautilus.FileInfo (compat
        # anciennes/nouvelles API). Item affiché si AU MOINS un fichier
        # régulier LOCAL (schème « file », pas un répertoire).
        ...
        item = Nautilus.MenuItem(
            name="Any2MD::convertir_en_md",
            label="Convertir en MD",
            tip="Convertit le(s) fichier(s) sélectionné(s) en Markdown (.md)",
            icon="text-x-generic",
        )
        item.connect("activate", _on_activate)
        return [item]
```

Le handler « activate » **retourne immédiatement `None`**, comme attendu par
l'API Nautilus : le travail est déporté dans un `threading.Thread` daemon
(pour ne jamais geler l'UI Nautilus), sans retourner le thread au callback.
Dans le thread, le callback appelle `subprocess.Popen(["any2md", "--", chemin])`
**séquentiellement, en liste d'arguments, jamais shell=True**, avec
`errors="replace"` (sortie non-UTF-8 tolérée) et un **timeout explicite de
300 s** (`TIMEOUT_CONVERSION_SECONDES`, processus tué au-delà) : les noms de
fichiers piégeux sont transmis intacts et un any2md qui pend est borné. Les
échecs sont collectés et résumés dans une notification **zenity** appelée
depuis le thread, uniquement si zenity est disponible (sinon, rien de
bloquant). `get_background_items` retourne `[]` (clic dans le vide : aucun
item).

**Fenêtre de progression et annulation (Lot 3c) :** pendant le lot, une
fenêtre `zenity --progress --pulsate --width=420` est pilotée **par pipes
depuis le thread de conversion** (jamais depuis le handler) : une ligne
`# texte` sur son stdin met à jour le label (« Conversion de « nom »
(i/n) » à chaque fichier), fermer le stdin ferme la fenêtre, et un clic sur
**Annuler** termine zenity avec le **code 1**. La barre est animée
(`--pulsate`) : any2md n'expose pas de progression interne, il n'y a pas de
pourcentage réel. Le thread surveille le `poll()` de zenity **entre les
fichiers et pendant l'attente** (sondes `communicate(timeout=0,1 s)`) : si
zenity termine en code 1, le processus any2md en cours est **tué**
(`kill` + `wait`, pipes fermés pour ne pas attendre d'éventuels
petits-enfants), les fichiers suivants ne sont pas convertis, et une
notification « Conversion annulée » (`zenity --warning`) est émise ; le
timeout de 300 s est préservé (`wait`/`communicate` bornés, kill sur
dépassement). En fin de lot, le stdin est fermé (fenêtre fermée) **avant**
la notification récapitulative. **Repli silencieux** : zenity absent
(`FileNotFoundError` au `Popen`) ou pilotage en échec (pipe cassé, etc.) →
conversion identique, sans fenêtre ; tout le pilotage zenity est entouré de
`try/except` défensifs — il ne fait jamais échouer la conversion.
**Verrou anti-concurrence** (corrige le mineur « double-clic » du Lot 3b) :
`threading.Lock` au niveau module, acquisition **non bloquante** dans le
handler — une activation pendant une conversion est refusée (notification
« Conversion déjà en cours… » si zenity dispo, émise dans un thread daemon
car `zenity --info` bloque) — relâché dans un `finally` par le thread.

**Durcissements issue de revue (S5/S7/S8/S12/S13/S14) :** le stdin de zenity
est passé en **non bloquant** (`os.set_blocking`) à l'ouverture — si zenity
ne lit pas, `write`/`flush` lève `BlockingIOError` et le pilotage est
abandonné définitivement (fermeture défensive immédiate), jamais de blocage
du thread ; les labels sont **assainis** (newlines/retours chariot →
espaces) pour ne pas injecter de ligne nue numérique (lue comme pourcentage
par zenity) ; any2md est lancé avec **`start_new_session=True`** et tué par
**`os.killpg`** (repli `proc.kill()`) — tout le groupe de processus meurt à
l'Annuler/timeout, petits-enfants compris ; `fermer()` **réape zenity après
`kill()`** (second `wait()` borné, constante
`TIMEOUT_FERMETURE_ZENITY_SECONDES`) — pas de zombie ; un **filet
`except Exception`** dans le thread notifie toute erreur inattendue
(« Erreur inattendue pendant la conversion »), et le handler entoure la
création/`start()` du thread d'un `try/except` qui relâche le verrou et
notifie sans propager d'exception dans Nautilus.

**Limite documentée (S10, sans changement de sémantique) :** si any2md
laisse un petit-enfant vivant qui hérite de ses pipes stdout/stderr,
`communicate()` attend l'EOF de ces pipes y compris après la mort du fils
direct → le fichier peut être marqué « timeout » à tort (faux positif) au
bout des 300 s alors que la conversion était terminée. any2md ne lance pas
de processus persistant en pratique ; si cela arrivait, la piste serait de
lire les pipes dans un thread dédié ou via des fichiers temporaires.

### Windows — Registry

```mermaid
flowchart LR
    A[Utilisateur] --> B[Clic droit
    dans Explorateur]
    B --> C[Convertir en MD]
    C --> D[Registry HKCR\*\shell]
    D --> E[any2md.bat "%1"]
    E --> F[Conversion]
```

**Clés Registry :**
```registry
[HKEY_CLASSES_ROOT\*\shell\Any2MD]
@="Convertir en MD"

[HKEY_CLASSES_ROOT\*\shell\Any2MD\command]
@="\"C:\Program Files\Any2MD\any2md.bat\" \"%1\""
```

### macOS — Automator

```mermaid
flowchart LR
    A[Utilisateur] --> B[Clic droit
    dans Finder]
    B --> C[Quick Actions]
    C --> D[Convertir en MD]
    D --> E[Workflow Automator]
    E --> F[Run Shell Script]
    F --> G[any2md "$f"]
    G --> H[Conversion]
```

**Configuration Automator :**
1. Ouvrir Automator → Nouveau → Quick Action
2. "Workflow receives: files or folders in Finder"
3. Ajouter "Run Shell Script" :
   ```bash
   for f in "$@"; do
       /usr/local/bin/any2md "$f"
   done
   ```
4. Enregistrer sous "Convertir en MD"

---

## Gestion des erreurs

### Hiérarchie des exceptions

```mermaid
classDiagram
    class Any2MDError {
        <<base>>
    }
    class ConversionError {
        +input_path: Path
        +converter_name: str
    }
    class UnsupportedFormatError {
        +format: FileFormat
    }
    class ToolNotFoundError {
        +tool_name: str
        +install_hint: str
    }
    class PermissionError {
        +path: Path
    }

    Any2MDError <|-- ConversionError
    Any2MDError <|-- UnsupportedFormatError
    Any2MDError <|-- ToolNotFoundError
    Any2MDError <|-- PermissionError
```

### Table des codes de retour

| Code | Signification | Action推荐 |
|------|--------------|-------------|
| `0` | Succès | Fichier .md généré |
| `1` | Erreur de conversion | Vérifier le format source |
| `2` | Format non supporté | Utiliser un autre outil |
| `3` | Outil manquant (pandoc) | Installer pandoc |
| `4` | Erreur de permission | Vérifier les droits |
| `5` | Fichier source introuvable | Vérifier le chemin |

### Stratégie de fallback

```mermaid
flowchart TB
    A[Conversion demandée] --> B{MarkItDown
disponible ?}
    B -->|Oui| C[Essai MarkItDown]
    B -->|Non| D{Pandoc
disponible ?}
    C -->|Succès| Z[OK]
    C -->|Échec| D
    D -->|Oui| E[Essai Pandoc]
    D -->|Non| F[Fallback]
    E -->|Succès| Z
    E -->|Échec| F
    F --> G{Copie possible ?}
    G -->|Oui| H[Copie brute]
    G -->|Non| I[Placeholder .md]
    H --> Z
    I --> Z
```

---

## Tests

### Stratégie de test

```mermaid
flowchart TB
    subgraph "Tests unitaires"
        A[detector.py] --> A1[test_detect_docx]
        A --> A2[test_detect_unknown]
        B[converters] --> B1[test_markitdown_can_handle]
        B --> B2[test_pandoc_format_map]
        B --> B3[test_fallback_always_true]
    end

    subgraph "Tests d'intégration"
        C[Conversion réelle] --> C1[test_docx_to_md]
        C --> C2[test_html_to_md]
        C --> C3[test_pdf_to_md]
    end

    subgraph "Tests multi-OS"
        D[CI GitHub Actions] --> D1[ubuntu-latest]
        D --> D2[windows-latest]
        D --> D3[macos-latest]
    end
```

### Structure des tests

```
tests/
├── __init__.py
├── conftest.py              # Fixtures communes
├── test_detector.py         # Tests de détection
├── test_cli.py              # Tests du CLI
├── converters/
│   ├── __init__.py
│   ├── test_markitdown.py
│   ├── test_pandoc.py
│   └── test_fallback.py
├── fixtures/                # Fichiers de test
│   ├── sample.docx
│   ├── sample.html
│   ├── sample.pdf
│   └── sample.txt
└── integration/
    ├── test_full_pipeline.py
    └── test_os_integration.py
```

### Commandes

```bash
# Tests unitaires
pytest tests/ -v

# Tests avec couverture
pytest tests/ --cov=any2md --cov-report=html

# Tests d'intégration (nécessite les outils)
pytest tests/integration/ -v --integration

# Tests multi-OS (via CI)
# Voir .github/workflows/tests.yml
```

---

## Contribution

### Workflow de développement

```mermaid
flowchart LR
    A[Fork] --> B[Branch feature/]
    B --> C[Tests d'abord
    TDD]
    C --> D[Implementation]
    D --> E[Tests verts]
    E --> F[Commit atomique]
    F --> G[Push]
    G --> H[Pull Request]
    H --> I[Review]
    I --> J[Merge]
```

### Conventions

| Élément | Convention |
|---------|------------|
| **Commits** | Conventional Commits (feat:, fix:, docs:, test:, refactor:) |
| **Branches** | `feature/xxx`, `fix/xxx`, `docs/xxx` |
| **Python** | Black + Ruff, type hints obligatoires |
| **Tests** | pytest, couverture > 80% |
| **Documentation** | docstrings Google style, README à jour |

### Ajouter un nouveau convertisseur

1. Créer `any2md/converters/mon_convertisseur.py`
2. Hériter de `BaseConverter`
3. Implémenter `can_handle()` et `convert()`
4. Ajouter à la liste `_converters` dans `__init__.py`
5. Ajouter les tests dans `tests/converters/`
6. Mettre à jour la documentation

```python
# Exemple : Nouveau convertisseur
from .base import BaseConverter
from ..detector import FileFormat

class MonConverter(BaseConverter):
    SUPPORTED = {FileFormat.XXX, FileFormat.YYY}

    def can_handle(self, file_format: FileFormat) -> bool:
        return file_format in self.SUPPORTED

    def convert(self, input_path: Path, output_path: Path) -> str:
        # Logique de conversion
        ...
        return str(output_path)
```

---

## Dépendances

### Diagramme de dépendances

```mermaid
graph TB
    subgraph "Any2MD"
        A[any2md/cli.py]
    end

    subgraph "Moteurs"
        B[markitdown]
        C[pandoc]
    end

    subgraph "Utilitaires"
        D[click]
        E[rich]
        F[python-magic]
    end

    A --> B
    A --> C
    A --> D
    A --> E
    A --> F
```

### Fichier `pyproject.toml`

```toml
[project]
name = "any2md"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "markitdown[all]>=0.0.1a2",
    "click>=8.1.0",
    "rich>=13.0.0",
    "python-magic>=0.4.27; sys_platform != 'win32'",
    "python-magic-bin>=0.4.14; sys_platform == 'win32'",
]

[project.optional-dependencies]
pandoc = ["pypandoc>=1.12"]
dev = [
    "pytest>=7.0",
    "pytest-cov>=4.0",
    "black>=23.0",
    "ruff>=0.1.0",
]

[project.scripts]
any2md = "any2md.cli:main"
```

---

## Sécurité

### Considérations

| Risque | Mitigation |
|--------|------------|
| Exécution de code malveillant | Pas d'eval(), pas d'exec(), inputs validés |
| Path traversal | Chemins résolus et validés |
| Dépendances vulnérables | Dependabot activé, audits réguliers |
| Secrets dans les logs | Aucun log de contenu de fichier |

### Validation des entrées

```python
def validate_input_path(path: Path) -> Path:
    """Valide et résout le chemin d'entrée."""
    resolved = path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Fichier introuvable: {path}")
    if not resolved.is_file():
        raise ValueError(f"N'est pas un fichier: {path}")
    return resolved
```

---

## Performance

### Benchmarks cibles

| Format | Taille | Temps cible |
|--------|--------|-------------|
| DOCX | < 1 Mo | < 2 s |
| PDF | < 10 Mo | < 5 s |
| HTML | < 5 Mo | < 1 s |
| Image | < 10 Mo | < 3 s (sans OCR) |

### Optimisations prévues

- [ ] Conversion asynchrone pour gros fichiers
- [ ] Cache de détection de format
- [ ] Mode batch (plusieurs fichiers)
- [ ] Barre de progression (rich)

---

*Document généré le 2026-02-16 — Version 0.1.0*
