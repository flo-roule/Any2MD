# Guide Utilisateur — Any2MD

> Convertissez vos fichiers en Markdown en un clic droit.

---

## Table des matières

1. [Qu'est-ce qu'Any2MD ?](#quest-ce-quany2md-)
2. [Installation](#installation)
3. [Utilisation](#utilisation)
4. [Formats supportés](#formats-supportés)
5. [Dépannage](#dépannage)
6. [FAQ](#faq)

---

## Qu'est-ce qu'Any2MD ?

Any2MD est un outil gratuit qui ajoute une option **"Convertir en MD"** dans le menu contextuel de votre gestionnaire de fichiers. En un clic droit, vous transformez :

- 📄 Documents Word, PDF, PowerPoint, Excel
- 🌐 Pages web HTML
- 📝 Fichiers techniques (LaTeX, reStructuredText...)
- 📊 Données (CSV, JSON, XML)
- 🖼️ Images (métadonnées)

...en fichiers **Markdown** (.md) faciles à lire, modifier et partager.

### Pourquoi Markdown ?

| Avantage | Description |
|----------|-------------|
| **Universel** | Lisible sur toutes les plateformes |
| **Léger** | Fichiers texte simples, pas de logiciel propriétaire |
| **Versionnable** | Parfait avec Git pour suivre les modifications |
| **Publiable** | Converti facilement en PDF, HTML, DOCX... |
| **Durable** | Lisible dans 10, 20, 50 ans sans logiciel spécifique |

---

## Installation

### Prérequis

| Système | Version minimale | Requis |
|---------|-----------------|--------|
| **Linux** | Ubuntu 20.04+, Fedora 35+, Arch | Python 3.10+ |
| **Windows** | Windows 10/11 | Python 3.10+ |
| **macOS** | macOS 12+ (Monterey) | Python 3.10+ |

### Installation automatique

#### Linux

Ouvrez un terminal et exécutez :

```bash
# Cloner le dépôt
git clone https://github.com/votre-username/Any2MD.git
cd Any2MD

# Lancer l'installateur
chmod +x install/install.sh
./install/install.sh
```

L'installateur (Linux uniquement pour l'instant — **macOS sera pris en charge au Lot 5**) vérifie que Python 3.10+ est présent, puis installe tout dans votre répertoire personnel, sans `sudo` :

| Élément | Emplacement |
|---------|-------------|
| Programme + environnement Python | `~/.local/share/any2md/` |
| Lanceur `any2md` | `~/.local/bin/any2md` |
| Option du menu contextuel Nautilus (extension Python) | `~/.local/share/nautilus-python/extensions/any2md.py` |

> 💡 **Prérequis du menu contextuel (Linux)** : l'option « Convertir en MD » est fournie par une **extension Nautilus Python** qui nécessite le paquet `python3-nautilus` **et Nautilus 43+** (Ubuntu 23.04+ ; **Ubuntu 22.04 / Nautilus ≤ 42 n'est pas supporté** pour le menu contextuel). Si la détection est négative, l'installateur l'indique sans faire échouer l'installation : installez le paquet puis redémarrez Nautilus :
>
> ```bash
> sudo apt install python3-nautilus
> nautilus -q
> ```
>
> La commande `any2md` reste utilisable en ligne de commande dans tous les cas (y compris sur Ubuntu 22.04).

L'installation est **idempotente** : vous pouvez relancer `./install/install.sh`, elle réinstalle proprement.

> ⚠️ **Attention — comportement destructif assumé** : la réinstallation **remplace** le contenu de `~/.local/share/any2md` (package et venv) ainsi que l'extension Nautilus. Les modifications manuelles faites dans ces emplacements sont **perdues** (un avertissement est affiché à chaque réinstallation). Par ailleurs, si `~/.local/bin/any2md` existe déjà sans être le lien symbolique créé par Any2MD (par exemple un script personnel), l'installateur **refuse de l'écraser** et s'arrête avec une erreur : supprimez-le manuellement puis relancez.

> 💡 Assurez-vous que `~/.local/bin` est dans votre `PATH` (c'est le cas par défaut sur Ubuntu récent). Sinon, ajoutez `export PATH="$HOME/.local/bin:$PATH"` à votre `~/.bashrc`.

#### macOS

macOS sera pris en charge au Lot 5. En attendant, vous pouvez utiliser Any2MD en ligne de commande (voir [Méthode 2](#méthode-2--ligne-de-commande)).

#### Windows

Ouvrez **PowerShell en administrateur** et exécutez :

```powershell
# Cloner le dépôt (ou télécharger le ZIP)
git clone https://github.com/votre-username/Any2MD.git
cd Any2MD

# Autoriser l'exécution de scripts (si nécessaire)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Lancer l'installateur
.\install\install.ps1
```

> ⚠️ **Note** : L'installation Windows nécessite les droits administrateur pour modifier le registre.

### Installation manuelle

Si vous préférez installer composant par composant :

<details>
<summary><b>Linux — Installation manuelle</b></summary>

```bash
# 1. Vérifier que Python 3.10+ est installé
python3 --version

# 2. Copier le projet dans ~/.local/share/any2md
mkdir -p ~/.local/share/any2md
cp -r any2md pyproject.toml README.md ~/.local/share/any2md/

# 3. Créer l'environnement virtuel et installer le package
python3 -m venv ~/.local/share/any2md/venv
~/.local/share/any2md/venv/bin/pip install ~/.local/share/any2md

# 4. Créer le lanceur
mkdir -p ~/.local/bin
ln -sf ~/.local/share/any2md/venv/bin/any2md ~/.local/bin/any2md

# 5. Installer le paquet python3-nautilus (prérequis du menu contextuel)
sudo apt install python3-nautilus

# 6. Ajouter l'extension Nautilus
mkdir -p ~/.local/share/nautilus-python/extensions
cp install/nautilus-python/any2md.py ~/.local/share/nautilus-python/extensions/

# 7. Redémarrer Nautilus
nautilus -q
```

</details>

<details>
<summary><b>Windows — Installation manuelle</b></summary>

```powershell
# 1. Installer Python depuis python.org (cocher "Add to PATH")

# 2. Ouvrir PowerShell en admin et créer l'environnement
$installDir = "$env:ProgramFiles\Any2MD"
New-Item -ItemType Directory -Path $installDir -Force
Set-Location $installDir

python -m venv venv
.\venv\Scripts\Activate.ps1
pip install markitdown[all] click rich

# 3. Créer le script wrapper
@"
@echo off
"$installDir\venv\Scripts\python.exe" -m any2md.cli %*
"@ | Out-File -FilePath "$installDir\any2md.bat" -Encoding ASCII

# 4. Ajouter au menu contextuel (Registry)
$regPath = "HKCR:\*\shell\Any2MD"
New-Item -Path $regPath -Force
Set-ItemProperty -Path $regPath -Name "(Default)" -Value "Convertir en MD"
New-Item -Path "$regPath\command" -Force
Set-ItemProperty -Path "$regPath\command" -Name "(Default)" -Value "`"$installDir\any2md.bat`" `"%1`""
```

</details>

<details>
<summary><b>macOS — Installation manuelle</b></summary>

```bash
# 1. Installer Python et les dépendances
brew install python@3.11 pandoc

# 2. Créer l'environnement
mkdir -p ~/.local/share/any2md
cd ~/.local/share/any2md
python3 -m venv venv
source venv/bin/activate
pip install markitdown[all] click rich

# 3. Créer le lanceur
cat > ~/.local/bin/any2md << 'EOF'
#!/bin/bash
source ~/.local/share/any2md/venv/bin/activate
python -m any2md.cli "$@"
EOF
chmod +x ~/.local/bin/any2md

# 4. Créer le Quick Action Automator
# Ouvrir Automator → Nouveau → Quick Action
# Configurer : "Workflow receives: files or folders in Finder"
# Ajouter "Run Shell Script" avec :
#   for f in "$@"; do ~/.local/bin/any2md "$f"; done
# Enregistrer sous "Convertir en MD"
```

</details>

### Vérification de l'installation

Ouvrez un terminal et tapez :

```bash
any2md --version
```

Vous devriez voir :
```
Any2MD 0.1.0
```

---

## Utilisation

### Méthode 1 : Menu contextuel (recommandée)

```mermaid
flowchart LR
    A[Explorateur de fichiers] --> B[Clic droit sur le fichier]
    B --> C{Menu contextuel}
    C -->|Linux| D[Convertir en MD]
    C -->|Windows| E[Convertir en MD]
    C -->|macOS| F[Quick Actions → Convertir en MD]
    D --> G[Fichier .md créé !]
    E --> G
    F --> G
```

1. **Ouvrez** votre gestionnaire de fichiers
2. **Naviguez** jusqu'au fichier à convertir
3. **Clic droit** sur le fichier
4. **Sélectionnez** :
   - **Linux** : `Convertir en MD` (directement dans le menu contextuel, via l'extension Nautilus Python)
   - **Windows** : `Convertir en MD`
   - **macOS** : `Quick Actions` → `Convertir en MD`
5. **Patientez** quelques secondes
6. **Le fichier .md** apparaît dans le même dossier !

> 💡 **Linux** : si l'option n'apparaît pas, vérifiez que le paquet `python3-nautilus` est installé (`sudo apt install python3-nautilus`), que l'extension est présente dans `~/.local/share/nautilus-python/extensions/any2md.py`, puis redémarrez Nautilus avec `nautilus -q` (ou déconnectez/reconnectez votre session).

### Fenêtre de progression et annulation (Linux)

Pendant la conversion lancée depuis le menu contextuel, une **fenêtre de progression** s'affiche (si le paquet `zenity` est installé) :

- une **barre animée** (activité — il n'y a pas de pourcentage réel, any2md n'expose pas de progression interne) ;
- le **nom du fichier en cours** et un **compteur** : « Conversion de « nom » (i/n) », mis à jour à chaque fichier ;
- un bouton **Annuler** : un clic interrompt la conversion — le fichier en cours est abandonné, les fichiers suivants ne sont **pas** convertis, et une notification « Conversion annulée » s'affiche.

À la fin du lot, la fenêtre se ferme et une notification récapitulative liste les éventuels échecs.

> 💡 `zenity` est **optionnel** : sans lui, la conversion fonctionne à l'identique, simplement **sans fenêtre** (notification finale si possible). Pour l'installer : `sudo apt install zenity`. L'installateur le signale d'ailleurs dans son message final si zenity est absent. Une conversion déjà en cours n'en lance pas une seconde (double-clic ignoré, avec notification « Conversion déjà en cours… »).

### Méthode 2 : Ligne de commande

Pour les utilisateurs avancés ou les scripts :

```bash
# Conversion simple
any2md document.docx
# → Crée document.md

# Spécifier le fichier de sortie
any2md document.docx -o mon-document.md

# Forcer la conversion (écrase l'existant)
any2md document.docx -f

# Aide
any2md --help
```

### Méthode 3 : Conversion par lot

```bash
# Convertir tous les DOCX d'un dossier
for f in *.docx; do
    any2md "$f"
done

# Ou avec find (Linux/macOS)
find . -name "*.docx" -exec any2md {} \;
```

---

## Formats supportés

### Documents bureautiques

| Format | Extension | Qualité | Notes |
|--------|-----------|---------|-------|
| Word | `.docx` | ⭐⭐⭐⭐⭐ | Texte, titres, listes, tableaux préservés |
| Word ancien | `.doc` | ⭐⭐⭐⭐ | Conversion via MarkItDown |
| OpenDocument | `.odt` | ⭐⭐⭐⭐⭐ | Support complet |
| PowerPoint | `.pptx` | ⭐⭐⭐⭐ | Chaque diapo → une section |
| Excel | `.xlsx` | ⭐⭐⭐⭐ | Chaque feuille → un tableau |
| PDF | `.pdf` | ⭐⭐⭐ | Texte extractible uniquement |
| RTF | `.rtf` | ⭐⭐⭐⭐ | Via Pandoc |

### Web et livres numériques

| Format | Extension | Qualité | Notes |
|--------|-----------|---------|-------|
| HTML | `.html`, `.htm` | ⭐⭐⭐⭐⭐ | Structure complète préservée |
| EPUB | `.epub` | ⭐⭐⭐⭐⭐ | Chapitres → sections |

### Documents techniques

| Format | Extension | Qualité | Notes |
|--------|-----------|---------|-------|
| LaTeX | `.tex` | ⭐⭐⭐⭐⭐ | Equations converties |
| reStructuredText | `.rst` | ⭐⭐⭐⭐⭐ | Documentation Python |
| AsciiDoc | `.adoc` | ⭐⭐⭐⭐⭐ | Documentation technique |
| Org-mode | `.org` | ⭐⭐⭐⭐⭐ | Emacs |
| Markdown | `.md` | ⭐⭐⭐⭐⭐ | Conversion entre saveurs |

### Données

| Format | Extension | Qualité | Notes |
|--------|-----------|---------|-------|
| CSV | `.csv` | ⭐⭐⭐⭐⭐ | Devient un tableau Markdown |
| JSON | `.json` | ⭐⭐⭐⭐ | Structure arborescente |
| XML | `.xml` | ⭐⭐⭐ | Selon la structure |

### Médias

| Format | Extension | Qualité | Notes |
|--------|-----------|---------|-------|
| Images | `.png`, `.jpg`, `.gif`... | ⭐⭐ | Métadonnées EXIF uniquement |
| Audio | `.mp3`, `.wav`... | ⭐ | Transcription (config requise) |

### Légende qualité

| Étoiles | Signification |
|---------|---------------|
| ⭐⭐⭐⭐⭐ | Conversion parfaite, mise en forme préservée |
| ⭐⭐⭐⭐ | Très bonne conversion, quelques ajustements possibles |
| ⭐⭐⭐ | Conversion correcte, mise en forme simplifiée |
| ⭐⭐ | Données partielles (métadonnées, texte brut) |
| ⭐ | Nécessite configuration supplémentaire |

---

## Dépannage

### L'option n'apparaît pas dans le menu contextuel

<details>
<summary><b>Linux (Nautilus)</b></summary>

```bash
# Vérifier que le paquet python3-nautilus est installé (prérequis)
python3 -c "from gi.repository import Nautilus" && echo OK
# Sinon : sudo apt install python3-nautilus

# Vérifier que l'extension existe
ls -la ~/.local/share/nautilus-python/extensions/any2md.py

# Redémarrer Nautilus
nautilus -q
```

Si ça ne fonctionne toujours pas, essayez de vous déconnecter/reconnecter.

</details>

<details>
<summary><b>Windows</b></summary>

```powershell
# Vérifier la clé de registre
Get-Item "HKCR:\*\shell\Any2MD"

# Recréer si nécessaire (en admin)
$regPath = "HKCR:\*\shell\Any2MD"
New-Item -Path $regPath -Force
Set-ItemProperty -Path $regPath -Name "(Default)" -Value "Convertir en MD"
New-Item -Path "$regPath\command" -Force
Set-ItemProperty -Path "$regPath\command" -Name "(Default)" -Value "`"C:\Program Files\Any2MD\any2md.bat`" `"%1`""
```

Redémarrez l'Explorateur Windows (Gestionnaire de tâches → Explorateur Windows → Redémarrer).

</details>

<details>
<summary><b>macOS</b></summary>

1. Ouvrez **Préférences Système** → **Extensions** → **Finder**
2. Vérifiez que **Convertir en MD** est coché
3. Si absent, recréez le Quick Action dans Automator

</details>

### La conversion échoue

| Message d'erreur | Cause probable | Solution |
|------------------|----------------|----------|
| `Format non supporté` | Extension inconnue | Vérifiez le tableau des formats supportés |
| `pandoc not found` | Pandoc non installé | `sudo apt install pandoc` (Linux) ou `brew install pandoc` (macOS) |
| `Permission denied` | Droits insuffisants | Vérifiez les permissions du dossier |
| `File not found` | Chemin incorrect | Utilisez des chemins absolus |
| `MarkItDown error` | Fichier corrompu | Essayez d'ouvrir le fichier original d'abord |

### « Conversion non disponible pour ce format (xxx) »

Aucun convertisseur n'a pu convertir le fichier : Any2MD crée quand même un
fichier `.md` **placeholder** (qui explique la situation) et affiche ce
message sur la sortie d'erreur. En ligne de commande, le **code de retour
est 3** (et non 0) : ne le confondez pas avec une conversion réussie.
Codes de retour : `0` succès, `1` erreur, `2` arguments invalides,
`3` conversion non disponible (placeholder créé), `5` fichier introuvable.

### Le fichier .md est vide ou incorrect

1. **Vérifiez le fichier original** : s'ouvre-t-il correctement ?
2. **Essayez en ligne de commande** pour voir les messages d'erreur :
   ```bash
   any2md fichier.docx
   ```
3. **Pour les PDF scannés** : la conversion ne fonctionne que sur le texte extractible. Utilisez d'abord un OCR.
4. **Pour les formats exotiques** : la conversion peut être partielle.

### Désinstallation

<details>
<summary><b>Linux</b></summary>

Depuis le dossier du projet :

```bash
./install/install.sh --uninstall
```

> ⚠️ **Attention — suppression large** : `--uninstall` supprime **tout** le répertoire `~/.local/share/any2md`, y compris d'éventuels fichiers que vous auriez ajoutés manuellement, ainsi que le lanceur `~/.local/bin/any2md` et l'extension Nautilus `~/.local/share/nautilus-python/extensions/any2md.py`. Un avertissement est affiché ; si vous lancez la commande depuis un **terminal interactif**, une confirmation vous est demandée (répondez `o` pour confirmer, autre chose pour abandonner) — dans un script ou un terminal non interactif, la suppression procède directement. Redémarrez ensuite Nautilus (`nautilus -q`) pour mettre à jour le menu contextuel.

</details>

<details>
<summary><b>Windows</b></summary>

```powershell
# Supprimer le programme (en admin)
Remove-Item -Recurse -Force "$env:ProgramFiles\Any2MD"

# Supprimer le menu contextuel
Remove-Item -Recurse -Force "HKCR:\*\shell\Any2MD"
```

</details>

<details>
<summary><b>macOS</b></summary>

```bash
# Supprimer le programme
rm -rf ~/.local/share/any2md
rm ~/.local/bin/any2md

# Supprimer le Quick Action
# Ouvrir Automator → Supprimer "Convertir en MD"
# Ou : rm ~/Library/Services/Convertir\ en\ MD.workflow
```

</details>

---

## FAQ

### L'outil est-il gratuit ?

Oui, Any2MD est open source et gratuit. Il utilise des bibliothèques elles-mêmes gratuites (MarkItDown de Microsoft, Pandoc).

### Mes fichiers sont-ils envoyés sur Internet ?

Non. Toute la conversion se fait **localement** sur votre ordinateur. Aucun fichier n'est uploadé.

### Puis-je convertir plusieurs fichiers à la fois ?

Oui ! Sélectionnez plusieurs fichiers, puis clic droit → Convertir en MD. Chaque fichier sera traité individuellement.

### La mise en forme est-elle préservée ?

Cela dépend du format source :
- **DOCX, HTML, EPUB** : excellents résultats, titres, listes, tableaux préservés
- **PDF** : texte préservé, mise en page simplifiée
- **Images** : seuls les métadonnées sont extraites

### Puis-je utiliser Any2MD au travail ?

Oui, sans restriction. C'est un outil local, aucun donnée ne quitte votre machine.

### Comment contribuer ?

Voir la [documentation technique](technique.md) section Contribution. Les pull requests sont bienvenues !

### Où sont stockés les fichiers convertis ?

Dans le **même dossier** que le fichier original, avec l'extension `.md`.

Exemple : `Documents/rapport.docx` → `Documents/rapport.md`

---

## Support

- 📖 [Documentation technique](technique.md)
- 🐛 [Signaler un bug](https://github.com/votre-username/Any2MD/issues)
- 💡 [Demander une fonctionnalité](https://github.com/votre-username/Any2MD/issues)
- 💬 [Discussions](https://github.com/votre-username/Any2MD/discussions)

---

*Dernière mise à jour : 2026-02-16 — Version 0.1.0*
