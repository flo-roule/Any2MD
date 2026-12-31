#!/usr/bin/env python3
"""Écrit docs/reference/ à partir du code : options, codes de retour et formats. Lancé par tools/documenter.py."""
import re
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from any2md import cli  # noqa: E402
from any2md.converters.base import ConversionError  # noqa: E402
from any2md.converters.fallback import FallbackConverter  # noqa: E402
from any2md.converters.markitdown_conv import MarkItDownConverter  # noqa: E402
from any2md.detector import EXTENSION_MAP, FileFormat  # noqa: E402

ENTETE = "<!-- Généré par tools/generer_reference.py : ne pas modifier à la main. -->\n\n"


def options() -> str:
    lignes = ["| Argument | Effet |", "|---|---|"]
    for a in cli.build_parser()._actions:
        noms = ", ".join(f"`{o}`" for o in a.option_strings) or f"`{a.dest}`"
        # L'aide de -h et --version vient d'argparse, dans la langue du système.
        aide = {"help": "Affiche l'aide.", "version": "Affiche la version."}.get(a.dest, a.help)
        aide = aide.replace("<", "&lt;").replace("|", "\\|")
        lignes.append(f"| {noms} | {aide} |")
    return "\n".join(lignes)


def codes() -> str:
    """Les codes décrits en tête de cli.py."""
    trouves = re.findall(r"^    (\d+) — (.+(?:\n {8}.+)*)", cli.__doc__, re.M)
    declares = {v for k, v in vars(cli).items() if k.startswith("EXIT_")}
    if not declares <= {int(n) for n, _ in trouves}:
        raise SystemExit("cli.py : un code EXIT_* n'est pas décrit en tête du fichier.")
    lignes = ["| Code | Sens |", "|---|---|"]
    return "\n".join(lignes + [f"| `{n}` | {' '.join(t.split())} |" for n, t in trouves])


def secours_convertit(extension: str) -> bool:
    """Le convertisseur de secours traite-t-il ce format, ou écrit-il seulement un fichier d'attente ?"""
    with tempfile.TemporaryDirectory() as d:
        source = Path(d, f"x{extension}")
        source.write_text("{}", encoding="utf-8")
        try:
            FallbackConverter().convert(source, Path(d, "sortie"))
        except ConversionError as e:
            return not e.placeholder
    return True


def formats() -> str:
    par_format: dict[FileFormat, list[str]] = {}
    for extension, f in EXTENSION_MAP.items():
        par_format.setdefault(f, []).append(extension)
    lignes = ["| Format | Extensions | Confié à MarkItDown | Conversion de secours |", "|---|---|---|---|"]
    for f, extensions in par_format.items():
        lignes.append(
            f"| {f.value} | {', '.join(f'`{e}`' for e in extensions)} "
            f"| {'oui' if f in MarkItDownConverter.SUPPORTED else 'non'} "
            f"| {'oui' if secours_convertit(extensions[0]) else 'non'} |"
        )
    return "\n".join(lignes)


def ecrire(nom: str, texte: str) -> None:
    (RACINE / "docs/reference" / nom).write_text(ENTETE + texte + "\n", encoding="utf-8", newline="\n")


ecrire("cli.md", f"# Ligne de commande\n\n{options()}\n\n## Codes de retour\n\n{codes()}")
ecrire(
    "formats.md",
    "# Formats reconnus\n\nMarkItDown est essayé d'abord, puis la conversion de secours. Si aucune n'aboutit :\n\n"
    "- format sans conversion de secours : Any2MD écrit un fichier d'attente et rend le code 3 ;\n"
    "- format avec conversion de secours : rien n'est écrit, code 1 ;\n"
    "- fichier non vide dont aucun texte n'est tiré : fichier d'attente, code 3.\n\n"
    "« Confié à MarkItDown » dit ce que tente le code, pas la qualité du résultat : voir les\n"
    "[limites connues](../utilisateur.md#limites-connues)."
    f"\n\n{formats()}",
)
