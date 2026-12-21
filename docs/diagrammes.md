# Diagrammes — Any2MD

> Collection de tous les diagrammes Mermaid du projet.

---

## Vue d'ensemble

### Architecture globale

```mermaid
graph TB
    subgraph Utilisateur
        A[Clic droit fichier] --> B{OS ?}
    end

    subgraph "Intégration OS native"
        B -->|Linux| C[Extension Nautilus Python]
        B -->|Windows| D[Registry Context Menu]
        B -->|macOS| E[Automator Quick Action]
    end

    subgraph "CLI Any2MD - Python"
        C --> F[any2md]
        D --> F
        E --> F
        F --> G[Détecteur de format]
        G --> H{Choix du moteur}
    end

    subgraph "Moteurs de conversion"
        H -->|Office, PDF, HTML, Images| I[MarkItDown
        Microsoft]
        H -->|LaTeX, RST, DocBook| J[Pandoc]
        H -->|Inconnu| K[Fallback
        Copie/Placeholder]
    end

    subgraph "Résultat"
        I --> L[Fichier .md]
        J --> L
        K --> L
    end
```

###_stack technique_)

```mermaid
graph LR
    subgraph "Interface utilisateur"
        A1[Nautilus
        Linux]
        A2[Explorateur
        Windows]
        A3[Finder
        macOS]
    end

    subgraph "Point d'entrée"
        B[any2md CLI
        Python 3.10+]
    end

    subgraph "Logique métier"
        C1[Détecteur
        de format]
        C2[Factory
        de convertisseurs]
        C3[Gestion
        d'erreurs]
    end

    subgraph "Moteurs externes"
        D1[MarkItDown
        pip package]
        D2[Pandoc
        binaire système]
    end

    A1 --> B
    A2 --> B
    A3 --> B
    B --> C1
    C1 --> C2
    C2 --> C3
    C2 --> D1
    C2 --> D2
```

---

## Flux de conversion

### Diagramme de séquence complet

```mermaid
sequenceDiagram
    autonumber
    participant U as Utilisateur
    participant FM as Gestionnaire
    participant OS as Script OS
    participant CLI as any2md CLI
    participant DET as Detector
    participant FAC as Factory
    participant CONV as Converter
    participant FS as Fichier .md

    U->>FM: Clic droit sur fichier.docx
    FM->>U: Affiche menu contextuel
    U->>FM: Sélectionne "Convertir en MD"
    FM->>OS: Exécute script natif
    OS->>CLI: any2md "/chemin/fichier.docx"

    CLI->>CLI: Parse arguments
    CLI->>DET: detect_format("fichier.docx")
    DET->>DET: Vérifie extension .docx
    DET-->>CLI: FileFormat.DOCX

    CLI->>FAC: get_converter(DOCX)
    FAC->>FAC: Itère sur _converters
    FAC-->>CLI: MarkItDownConverter

    CLI->>CONV: convert(input, output)
    CONV->>CONV: MarkItDown().convert(input)
    CONV->>FS: write(result.text_content)
    FS-->>CONV: OK
    CONV-->>CLI: "/chemin/fichier.md"

    CLI-->>OS: Code retour 0
    OS-->>FM: Notification succès
    FM-->>U: "Conversion réussie !"
```

### Diagramme d'activité

```mermaid
flowchart TD
    A([Début]) --> B[Fichier sélectionné]
    B --> C{Fichier existe ?}
    C -->|Non| D[Erreur: Fichier introuvable]
    C -->|Oui| E[Détecter le format]

    E --> F{Extension connue ?}
    F -->|Oui| G[Mapper vers FileFormat]
    F -->|Non| H{MIME détectable ?}
    H -->|Oui| I[Déduire par MIME]
    H -->|Non| J[FileFormat.UNKNOWN]

    G --> K{Format supporté ?}
    I --> K
    J --> K

    K -->|MarkItDown| L[Conversion MarkItDown]
    K -->|Pandoc| M[Conversion Pandoc]
    K -->|Inconnu| N[Fallback]

    L --> O{Succès ?}
    M --> O
    N --> P[Copie ou Placeholder]

    O -->|Oui| Q[Écrire fichier .md]
    O -->|Non| R{Essayer fallback ?}
    R -->|Oui| N
    R -->|Non| S[Erreur conversion]

    P --> Q
    Q --> T([Fin: Succès])
    D --> U([Fin: Erreur])
    S --> U
```

### Machine à états

```mermaid
stateDiagram-v2
    [*] --> Idle

    Idle --> Received: Fichier reçu
    Received --> Detecting: Lecture métadonnées

    Detecting --> MarkItDown: Format Office/PDF/HTML
    Detecting --> Pandoc: Format technique
    Detecting --> Fallback: Format inconnu
    Detecting --> Error: Fichier illisible

    MarkItDown --> Success: Conversion OK
    MarkItDown --> Pandoc: Échec → essai Pandoc
    MarkItDown --> Fallback: Échec → fallback

    Pandoc --> Success: Conversion OK
    Pandoc --> Fallback: Échec → fallback

    Fallback --> Success: Copie/Placeholder OK
    Fallback --> Error: Échec total

    Success --> [*]: Fichier .md généré
    Error --> [*]: Code retour erreur
```

---

## Architecture logicielle

### Diagramme de classes UML

```mermaid
classDiagram
    class CliApp {
        +main()$ int
        -parse_args() Arguments
        -validate_input(path) Path
    }

    class Detector {
        +EXTENSION_MAP: Dict~str, FileFormat~
        +detect_format(path) FileFormat
        -detect_by_extension(path) FileFormat
        -detect_by_mime(path) FileFormat
    }

    class FileFormat {
        <<enumeration>>
        DOCX
        DOC
        ODT
        PPTX
        XLSX
        PDF
        RTF
        HTML
        EPUB
        LATEX
        RST
        ASCIIDOC
        ORG
        CSV
        JSON
        XML
        IMAGE
        AUDIO
        TEXT
        MARKDOWN
        UNKNOWN
    }

    class ConverterFactory {
        -_converters: List~BaseConverter~
        +get_converter(format)$ BaseConverter
        +register(converter) void
    }

    class BaseConverter {
        <<abstract>>
        +can_handle(format)* bool
        +convert(input, output)* str
        #validate_paths(input, output) void
    }

    class MarkItDownConverter {
        +SUPPORTED: Set~FileFormat~
        -_md: MarkItDown
        +can_handle(format) bool
        +convert(input, output) str
    }

    class PandocConverter {
        +SUPPORTED: Set~FileFormat~
        +PANDOC_FORMAT_MAP: Dict
        +can_handle(format) bool
        +convert(input, output) str
        -_run_pandoc(args) void
        -_check_pandoc_installed() bool
    }

    class FallbackConverter {
        +can_handle(format) bool
        +convert(input, output) str
        -_copy_text_file(input, output) void
        -_create_placeholder(input, output) void
    }

    class ConversionError {
        +input_path: Path
        +converter_name: str
        +original_error: Exception
    }

    CliApp --> Detector : utilise
    CliApp --> ConverterFactory : utilise
    Detector --> FileFormat : retourne
    ConverterFactory --> BaseConverter : gère
    BaseConverter <|-- MarkItDownConverter
    BaseConverter <|-- PandocConverter
    BaseConverter <|-- FallbackConverter
    MarkItDownConverter ..> ConversionError : lève
    PandocConverter ..> ConversionError : lève
```

### Diagramme de composants

```mermaid
graph TB
    subgraph "Package any2md"
        direction TB

        subgraph "Entry Point"
            A[cli.py
            __main__]
        end

        subgraph "Core"
            B[detector.py]
            C[config.py]
            D[utils.py]
        end

        subgraph "Converters"
            E[converters/__init__.py
            Factory]
            F[converters/base.py
            BaseConverter]
            G[converters/markitdown_conv.py]
            H[converters/pandoc_conv.py]
            I[converters/fallback.py]
        end
    end

    subgraph "Dépendances externes"
        J[(markitdown
        Python package)]
        K[(pandoc
        System binary)]
        L[(python-magic
        MIME detection)]
    end

    A --> B
    A --> E
    B --> L
    E --> F
    E --> G
    E --> H
    E --> I
    G --> J
    H --> K
    F --> B
```

### Diagramme de déploiement

```mermaid
graph LR
    subgraph "Machine utilisateur"
        subgraph "Linux"
            A1[~/.local/bin/any2md]
            A2[~/.local/share/any2md/]
            A3[~/.local/share/nautilus-python/extensions/]
        end

        subgraph "Windows"
            B1[C:\Program Files\Any2MD\]
            B2[Registry: HKCR\*\shell\Any2MD]
        end

        subgraph "macOS"
            C1[~/.local/bin/any2md]
            C2[~/.local/share/any2md/]
            C3[~/Library/Services/Convertir en MD.workflow]
        end
    end

    subgraph "Dépendances système"
        D[Python 3.10+]
        E[Pandoc optionnel]
    end

    A1 --> D
    B1 --> D
    C1 --> D
    A2 --> E
    B1 --> E
    C2 --> E
```

---

## Intégration OS

### Linux — Nautilus

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant N as Nautilus
    participant E as Extension any2md.py
    participant A as any2md

    U->>N: Clic droit sur fichier(s)
    N->>N: Charge les extensions Python
    Note over N: ~/.local/share/nautilus-python/extensions/
    Note over N: (requiert python3-nautilus)
    N->>E: get_file_items(fichiers)
    E->>E: Filtre : fichiers réguliers
    Note over E: locaux uniquement (schème file)
    E-->>N: Item « Convertir en MD »
    N->>U: Affiche l'item dans le menu
    Note over N: contextuel (niveau racine)
    U->>N: Clique "Convertir en MD"
    N->>E: Signal « activate »
    E->>A: subprocess.run(["any2md", "--", chemin])
    Note over E,A: Séquentiel, liste d'arguments,
    Note over E,A: jamais shell=True
    A->>A: Conversion...
    A-->>E: Code retour
    E->>E: Collecte les échecs
    opt zenity disponible et échecs
        E->>U: Notification zenity récapitulative
    end
    N->>U: Fichier .md visible
```

### Windows — Registry

```mermaid
flowchart TB
    subgraph "Registry Windows"
        A[HKCR\*\shell] --> B[Any2MD]
        B --> C[Valeur par défaut:
        "Convertir en MD"]
        B --> D[command]
        D --> E[Valeur:
        "any2md.bat %1"]
    end

    subgraph "Exécution"
        F[Clic droit] --> G[Lit registry]
        G --> H[Lance any2md.bat]
        H --> I[Python -m any2md.cli]
        I --> J[Conversion]
    end
```

### macOS — Automator

```mermaid
flowchart LR
    subgraph "Automator Workflow"
        A[Quick Action
        "Convertir en MD"] --> B[Recevoir:
        files/folders in Finder]
        B --> C[Action:
        Run Shell Script]
        C --> D[Script:
        for f in "$@"; do
        any2md "$f"; done]
    end

    subgraph "Finder"
        E[Clic droit] --> F[Services/Quick Actions]
        F --> A
    end

    D --> G[Résultat .md
dans le même dossier]
```

---

## Gestion des erreurs

### Arbre de décision des erreurs

```mermaid
flowchart TD
    A[Erreur survenue] --> B{Type d'erreur ?}

    B -->|Fichier introuvable| C[Code 5
    Afficher: "Fichier non trouvé"]
    B -->|Permission refusée| D[Code 4
    Afficher: "Droits insuffisants"]
    B -->|Format non supporté| E[Code 2
    Afficher: "Format non supporté"]
    B -->|Outil manquant| F{Quel outil ?}
    B -->|Erreur conversion| G{Tentative fallback ?}

    F -->|pandoc| H[Code 3
    "Installez pandoc"]
    F -->|markitdown| I[Code 3
    "Réinstallez Any2MD"]

    G -->|Oui| J[Essayer convertisseur suivant]
    G -->|Non| K[Code 1
    "Échec de conversion"]

    J --> L{Tous essayés ?}
    L -->|Oui| M[Fallback final]
    L -->|Non| N[Convertisseur suivant]
```

### Hiérarchie des exceptions

```mermaid
classDiagram
    class Any2MDError {
        <<base exception>>
        +message: str
        +code: int
    }

    class ConversionError {
        +input_path: Path
        +output_path: Path
        +converter_name: str
        +original_error: Exception
    }

    class UnsupportedFormatError {
        +format: FileFormat
        +supported_formats: List~FileFormat~
    }

    class ToolNotFoundError {
        +tool_name: str
        +install_command: str
    }

    class ValidationError {
        +field: str
        +value: Any
        +reason: str
    }

    class PermissionError {
        +path: Path
        +operation: str
    }

    Any2MDError <|-- ConversionError
    Any2MDError <|-- UnsupportedFormatError
    Any2MDError <|-- ToolNotFoundError
    Any2MDError <|-- ValidationError
    Any2MDError <|-- PermissionError
```

---

## Tests

### Pyramide de tests

```mermaid
graph TB
    subgraph "Tests E2E - Peu nombreux"
        A1[Installation complète
        sur OS réel]
        A2[Menu contextuel
        fonctionnel]
    end

    subgraph "Tests d'intégration - Moyens"
        B1[Conversion DOCX → MD
        fichier réel]
        B2[Conversion PDF → MD
        fichier réel]
        B3[Chaîne complète
        CLI → résultat]
    end

    subgraph "Tests unitaires - Nombreux"
        C1[detect_format .docx → DOCX]
        C2[detect_format .xyz → UNKNOWN]
        C3[MarkItDown.can_handle DOCX → True]
        C4[Pandoc.can_handle LATEX → True]
        C5[Fallback.can_handle ANY → True]
        C6[Factory retourne bon convertisseur]
    end

    A1 --> B1
    A2 --> B2
    B1 --> C1
    B2 --> C2
    B3 --> C3
```

### Couverture de tests par module

```mermaid
graph LR
    subgraph "Module"
        A[detector.py
        Objectif: 100%]
        B[cli.py
        Objectif: 90%]
        C[converters/base.py
        Objectif: 100%]
        D[converters/markitdown.py
        Objectif: 85%]
        E[converters/pandoc.py
        Objectif: 85%]
        F[converters/fallback.py
        Objectif: 100%]
    end

    subgraph "Types de tests"
        G[Tests nominaux]
        H[Tests limites]
        I[Tests erreurs]
        J[Tests mockés]
    end

    A --> G
    A --> H
    A --> I
    B --> G
    B --> I
    C --> G
    D --> G
    D --> J
    E --> G
    E --> J
    F --> G
    F --> H
```

---

## Roadmap

### Diagramme de Gantt simplifié

```mermaid
gantt
    title Roadmap Any2MD
    dateFormat  YYYY-MM-DD
    section Phase 1 - MVP
    CLI Python basique           :a1, 2026-02-17, 7d
    Détecteur de format          :a2, after a1, 3d
    Convertisseur MarkItDown     :a3, after a2, 5d
    Convertisseur Fallback       :a4, after a3, 2d
    Tests unitaires              :a5, after a4, 3d

    section Phase 2 - Linux
    Extension Nautilus             :b1, after a5, 2d
    Installateur Linux           :b2, after b1, 3d
    Tests integration Linux      :b3, after b2, 2d

    section Phase 3 - Multi-OS
    Installateur Windows         :c1, after b3, 5d
    Registry Windows             :c2, after c1, 2d
    Installateur macOS           :c3, after c2, 3d
    Automator macOS              :c4, after c3, 2d

    section Phase 4 - Qualité
    Support Pandoc               :d1, after c4, 5d
    CI multi-OS                  :d2, after d1, 3d
    Documentation complète       :d3, after d2, 4d
```

### Dépendances entre lots

```mermaid
graph LR
    subgraph "Lot 1 - Fondations"
        A1[Structure projet]
        A2[CLI basique]
        A3[Détecteur format]
    end

    subgraph "Lot 2 - Convertisseurs"
        B1[BaseConverter]
        B2[MarkItDown]
        B3[Fallback]
    end

    subgraph "Lot 3 - Linux"
        C1[Extension Nautilus]
        C2[Installateur sh]
    end

    subgraph "Lot 4 - Windows"
        D1[Installateur ps1]
        D2[Registry]
    end

    subgraph "Lot 5 - macOS"
        E1[Installateur macOS]
        E2[Automator]
    end

    subgraph "Lot 6 - Avancé"
        F1[Pandoc]
        F2[CI/CD]
    end

    A1 --> A2
    A2 --> A3
    A3 --> B1
    B1 --> B2
    B1 --> B3
    B2 --> C1
    B3 --> C1
    C1 --> C2
    C2 --> D1
    D1 --> D2
    D2 --> E1
    E1 --> E2
    E2 --> F1
    F1 --> F2
```

---

*Document généré le 2026-02-16 — Version 0.1.0*
