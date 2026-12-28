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
- 📊 Données (CSV, JSON)
- 🖼️ Images PNG et JPEG (métadonnées, si `exiftool` est installé)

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

| Système | Prise en charge |
|---------|-----------------|
| **Linux** | commande et menu contextuel (Nautilus 43+) ; Python 3.10+ |
| **macOS, Windows** | pas encore : aucun installateur, voir le [plan](plan-implementation.md) |

### Installation automatique

#### Linux

Ouvrez un terminal et exécutez :

```bash
# Cloner le dépôt
git clone https://github.com/flo-roule/Any2MD.git
cd Any2MD

# Lancer l'installateur
chmod +x install/install.sh
./install/install.sh
```

L'installateur vérifie que Python 3.10+ est présent, puis installe tout dans votre répertoire personnel, sans `sudo` :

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

1. **Ouvrez** votre gestionnaire de fichiers
2. **Naviguez** jusqu'au fichier à convertir
3. **Clic droit** sur le fichier
4. **Sélectionnez** `Convertir en MD`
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

La liste exacte vient du code : [formats reconnus](reference/formats.md).

### Limites connues

| Format | Ce qui se passe |
|--------|-----------------|
| PDF scanné | seul le texte extractible est repris ; sans texte, fichier d'attente et code 3 : passer d'abord un OCR |
| `.doc`, `.odt` | pas de conversion : fichier d'attente et code 3 |
| LaTeX, reStructuredText, AsciiDoc, Org | pas de conversion : fichier d'attente et code 3 |
| `.rtf`, `.xml` | contenu recopié tel quel, sans mise en forme |
| `.png`, `.jpg`, `.jpeg` | métadonnées seulement ; sans `exiftool`, fichier d'attente et code 3 |
| `.gif`, `.bmp`, `.webp`, `.flac` | pas de conversion : fichier d'attente et code 3 |
| `.txt` | lu en UTF-8 ; un autre encodage peut être refusé, avec le code 1 |
| `.wav`, `.mp3`, `.m4a` | transcription par un service en ligne, voir l'avertissement |

> ⚠️ **Audio : le contenu sort de votre ordinateur.** Pour ces trois extensions, la bibliothèque MarkItDown envoie le son
> au service de reconnaissance vocale de Google. Ne convertissez pas d'enregistrement confidentiel.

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

### La conversion échoue

| Message | Cause probable | Solution |
|---------|----------------|----------|
| `fichier introuvable` | chemin faux, ou dossier | vérifier le chemin |
| `le fichier de sortie existe déjà` | conversion déjà faite | `-f` pour remplacer, `-o` pour un autre nom |
| `serait identique au fichier source` | la source est déjà un `.md` | `-o` pour un autre nom |
| `échec de la conversion` | fichier abîmé, protégé, ou texte qui n'est pas en UTF-8 | l'ouvrir dans son application d'origine, ou l'enregistrer en UTF-8 |

### « Conversion non disponible pour ce format (xxx) »

Aucun convertisseur n'a pu convertir le fichier : Any2MD crée quand même un
fichier `.md` **placeholder** (qui explique la situation) et affiche ce
message sur la sortie d'erreur. En ligne de commande, le **code de retour
est 3** (et non 0) : ne le confondez pas avec une conversion réussie.
Tous les codes : [référence](reference/cli.md#codes-de-retour).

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

---

## FAQ

### L'outil est-il gratuit ?

Oui, Any2MD est open source et gratuit. Il utilise des bibliothèques elles-mêmes gratuites (MarkItDown de Microsoft).

### Mes fichiers sont-ils envoyés sur Internet ?

Non, sauf l'audio : voir les [limites connues](#limites-connues). Toutes les autres conversions se font sur votre ordinateur.

### Puis-je convertir plusieurs fichiers à la fois ?

Oui ! Sélectionnez plusieurs fichiers, puis clic droit → Convertir en MD. Chaque fichier sera traité individuellement.

### La mise en forme est-elle préservée ?

Cela dépend du format source :
- **DOCX, HTML, EPUB** : excellents résultats, titres, listes, tableaux préservés
- **PDF** : texte préservé, mise en page simplifiée
- **Images PNG et JPEG** : seules les métadonnées sont extraites, si `exiftool` est installé

### Puis-je utiliser Any2MD au travail ?

Oui, en évitant les fichiers audio, envoyés à Google (voir les [limites connues](#limites-connues)).

### Comment contribuer ?

Voir le [guide de contribution](../CONTRIBUTING.md). Les pull requests sont bienvenues !

### Où sont stockés les fichiers convertis ?

Dans le **même dossier** que le fichier original, avec l'extension `.md`.

Exemple : `Documents/rapport.docx` → `Documents/rapport.md`

---

## Support

- 📖 [Architecture](architecture/README.md)
- 🐛 [Signaler un bug](https://github.com/flo-roule/Any2MD/issues)
- 💡 [Demander une fonctionnalité](https://github.com/flo-roule/Any2MD/issues)
