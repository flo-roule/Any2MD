# Any2MD

> Convertissez un fichier en Markdown d'un clic droit.

Any2MD ajoute **« Convertir en MD »** au menu contextuel de Nautilus, sous Linux, et fournit la commande `any2md`. Il
convertit notamment DOCX, PPTX, XLSX, PDF, HTML, EPUB, CSV et JSON : voir les [formats reconnus](docs/reference/formats.md).

La conversion se fait sur votre ordinateur, **sauf pour l'audio** (`.wav`, `.mp3`, `.m4a`), envoyé au service de
reconnaissance vocale de Google par la bibliothèque MarkItDown.

Windows et macOS ne sont pas encore pris en charge.

## Installer

Python 3.10 ou plus. Le menu contextuel demande aussi Nautilus 43+ et le paquet `python3-nautilus`.

```bash
sudo apt install python3-nautilus zenity   # menu contextuel et fenêtre d'avancement
git clone https://github.com/flo-roule/Any2MD.git
cd Any2MD
./install/install.sh
nautilus -q
```

## Utiliser

Clic droit sur un fichier, puis « Convertir en MD » : le `.md` apparaît à côté. Ou en ligne de commande :

```bash
any2md document.docx              # crée document.md
any2md document.docx -o sortie.md
```

## Documentation

| Page | Pour |
|---|---|
| [Guide utilisateur](docs/utilisateur.md) | installer, utiliser, dépanner |
| [Contribuer](CONTRIBUTING.md) | préparer son poste, tester, proposer un changement |
| [Architecture](docs/architecture/README.md) | comprendre les blocs et les flux |
| [Ligne de commande](docs/reference/cli.md) | options et codes de retour |
| [Plan](docs/plan-implementation.md) | ce qui est prévu |

## Licence

MIT, déclarée dans [pyproject.toml](pyproject.toml).

Any2MD s'appuie sur [MarkItDown](https://github.com/microsoft/markitdown).
