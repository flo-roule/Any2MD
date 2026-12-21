# Any2MD

> Convertissez n'importe quel fichier en Markdown en un clic droit.

Any2MD ajoute une option **"Convertir en MD"** dans le menu contextuel de votre gestionnaire de fichiers (Linux, Windows, macOS). En un clic, transformez vos documents Word, PDF, pages web, fichiers techniques et bien plus en fichiers Markdown (.md).

---

## ✨ Fonctionnalités

- 🖱️ **Intégration native** : Menu contextuel sur Linux, Windows et macOS
- 📄 **Formats variés** : DOCX, PDF, HTML, LaTeX, CSV, images, et plus
- 🔧 **Multi-moteurs** : MarkItDown (principal) + Pandoc (technique) + Fallback
- 🌍 **Multi-plateforme** : Linux, Windows, macOS
- 🔒 **100% local** : Vos fichiers ne quittent jamais votre ordinateur
- 📦 **Gratuit et open source**

---

## 🚀 Démarrage rapide

### Installation

**Linux / macOS :**
```bash
git clone https://github.com/votre-username/Any2MD.git
cd Any2MD
chmod +x install/install.sh
./install/install.sh
```

> 💡 **Linux — menu contextuel** : l'option « Convertir en MD » est fournie par une extension Nautilus Python qui nécessite le paquet `python3-nautilus` (`sudo apt install python3-nautilus`), puis `nautilus -q` pour redémarrer Nautilus. Sans lui, la commande `any2md` reste utilisable en ligne de commande.

**Windows (PowerShell admin) :**
```powershell
git clone https://github.com/votre-username/Any2MD.git
cd Any2MD
.\install\install.ps1
```

### Utilisation

1. **Clic droit** sur un fichier dans votre gestionnaire de fichiers
2. **Sélectionnez** "Convertir en MD" (directement dans le menu contextuel, y compris sur Linux via l'extension Nautilus)
3. **Le fichier .md** apparaît dans le même dossier !

Ou en ligne de commande :
```bash
any2md document.docx          # Crée document.md
any2md document.docx -o out.md  # Spécifie la sortie
```

---

## 📚 Documentation

| Document | Description |
|----------|-------------|
| **[Guide utilisateur](docs/utilisateur.md)** | Installation, utilisation, dépannage, FAQ |
| **[Documentation technique](docs/technique.md)** | Architecture, API, contribution, tests |
| **[Diagrammes](docs/diagrammes.md)** | Tous les schémas Mermaid du projet |
| **[Plan d'implémentation](docs/plan-implementation.md)** | Découpage en lots avec critères d'acceptation |

---

## 📋 Formats supportés

| Catégorie | Formats | Moteur |
|-----------|---------|--------|
| **Bureautique** | DOCX, DOC, ODT, PPTX, XLSX, PDF, RTF | MarkItDown |
| **Web** | HTML, EPUB | MarkItDown / Pandoc |
| **Technique** | LaTeX, RST, AsciiDoc, Org, DocBook | Pandoc |
| **Données** | CSV, JSON, XML | MarkItDown |
| **Médias** | Images (métadonnées), Audio (transcription) | MarkItDown |
| **Texte** | TXT, MD | Copie directe |

Voir la [liste complète](docs/utilisateur.md#formats-supportés) dans le guide utilisateur.

---

## 🏗️ Architecture

```mermaid
graph LR
    A[Clic droit] --> B{OS ?}
    B -->|Linux| C[Extension Nautilus]
    B -->|Windows| D[Registry]
    B -->|macOS| E[Automator]
    C --> F[any2md CLI]
    D --> F
    E --> F
    F --> G{Détection}
    G --> H[MarkItDown]
    G --> I[Pandoc]
    G --> J[Fallback]
    H --> K[Fichier .md]
    I --> K
    J --> K
```

Plus de diagrammes dans [**docs/diagrammes.md**](docs/diagrammes.md).

---

## 🗺️ Roadmap

| Version | Contenu | Statut |
|---------|---------|--------|
| **0.1.0** | MVP Linux (CLI + Nautilus) | 🔄 En cours |
| **0.2.0** | Support Windows et macOS | ⬜ À venir |
| **0.3.0** | Pandoc + CI multi-OS | ⬜ À venir |
| **1.0.0** | Version stable | ⬜ À venir |

Suivez l'avancement dans le [**plan d'implémentation**](docs/plan-implementation.md).

---

## 🛠️ Développement

### Prérequis

- Python 3.10+
- Git

### Installation pour développement

```bash
git clone https://github.com/votre-username/Any2MD.git
cd Any2MD
python -m venv venv
source venv/bin/activate  # Linux/macOS
# ou .\venv\Scripts\Activate.ps1  # Windows
pip install -e ".[dev]"
```

### Lancer les tests

```bash
pytest tests/ -v
pytest tests/ --cov=any2md --cov-report=html
```

### Structure du projet

```
Any2MD/
├── any2md/              # Package Python principal
│   ├── cli.py           # Point d'entrée CLI
│   ├── detector.py      # Détection de format
│   └── converters/      # Moteurs de conversion
├── install/             # Installateurs multi-OS
├── docs/                # Documentation
├── tests/               # Tests unitaires et d'intégration
├── pyproject.toml       # Configuration du package
└── README.md            # Ce fichier
```

---

## 🤝 Contribution

Les contributions sont bienvenues ! Consultez la [documentation technique](docs/technique.md#contribution) pour :

- Le workflow de développement
- Les conventions de code
- Comment ajouter un nouveau convertisseur

---

## 📄 Licence

Ce projet est sous licence MIT. Voir le fichier `LICENSE` pour plus de détails.

---

## 🙏 Remerciements

- **[MarkItDown](https://github.com/microsoft/markitdown)** de Microsoft pour la conversion de documents
- **[Pandoc](https://pandoc.org/)** pour les formats techniques
- La communauté open source

---

## 📞 Support

- 🐛 [Signaler un bug](https://github.com/votre-username/Any2MD/issues)
- 💡 [Demander une fonctionnalité](https://github.com/votre-username/Any2MD/issues)
- 💬 [Discussions](https://github.com/votre-username/Any2MD/discussions)
- 📧 Contact : votre-email@example.com

---

*Fait avec ❤️ pour la communauté Markdown*
