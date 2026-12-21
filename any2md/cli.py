"""Point d'entrée CLI d'Any2MD.

Lot 1 — fondations : parsing des arguments (argparse), appel du détecteur
de format, gestion des codes de retour.
Lot 2 — conversion effective : chaîne de responsabilité des convertisseurs
(MarkItDown puis fallback maison), options -o/-f fonctionnelles, refus
d'écraser une sortie existante sans -f.

Codes de retour :
    0 — succès (conversion effectuée)
    1 — erreur de conversion ou de choix du fichier de sortie
    2 — arguments invalides (argparse)
    3 — conversion non disponible pour ce format : aucun convertisseur n'a
        pu convertir le fichier ; un fichier placeholder a été créé
        (jamais de faux « Conversion réussie » dans ce cas)
    5 — fichier d'entrée introuvable
"""

import argparse
import sys
from collections.abc import Sequence
from os.path import normcase
from pathlib import Path

from any2md import __version__
from any2md.converters import get_converters
from any2md.converters.base import ConversionError
from any2md.detector import detect_format

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_UNAVAILABLE = 3
EXIT_FILE_NOT_FOUND = 5


def _paths_identical(input_path: Path, output_path: Path) -> bool:
    """Détermine si la sortie désigne le même fichier que la source.

    Couvre trois cas :
    - même chemin (comparaison de resolve()) ;
    - chemins ne différant que par la casse sur un FS insensible à la
      casse (normcase, Windows/macOS) ;
    - hardlinks : chemins différents mais même couple (st_dev, st_ino).
    """
    resolved_input = input_path.resolve()
    resolved_output = output_path.resolve()
    if resolved_input == resolved_output:
        return True
    if normcase(str(resolved_input)) == normcase(str(resolved_output)):
        return True
    try:
        stat_input = input_path.stat()
        stat_output = output_path.stat()
    except OSError:
        return False
    return (stat_input.st_dev, stat_input.st_ino) == (
        stat_output.st_dev,
        stat_output.st_ino,
    )


def build_parser() -> argparse.ArgumentParser:
    """Construit le parseur d'arguments de la CLI."""
    parser = argparse.ArgumentParser(
        prog="any2md",
        description="Convertit n'importe quel fichier en Markdown.",
    )
    parser.add_argument(
        "file",
        help="Fichier source à convertir.",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Fichier de sortie Markdown (défaut : <source>.md).",
    )
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Écrase le fichier de sortie s'il existe déjà.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"Any2MD {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Point d'entrée de la CLI. Retourne le code de sortie."""
    parser = build_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.file)
    # is_file() (et non exists()) : refuse aussi les répertoires et les
    # liens symboliques cassés.
    if not input_path.is_file():
        print(f"Erreur : fichier introuvable : {args.file}", file=sys.stderr)
        return EXIT_FILE_NOT_FOUND

    file_format = detect_format(input_path)
    print(f"Format détecté : {file_format.value}")

    output_path = (
        Path(args.output) if args.output is not None else input_path.with_suffix(".md")
    )

    if _paths_identical(input_path, output_path):
        print(
            "Erreur : le fichier de sortie serait identique au fichier source."
            " Utilisez -o pour choisir un autre nom.",
            file=sys.stderr,
        )
        return EXIT_ERROR

    if output_path.exists() and not args.force:
        print(
            f"Erreur : le fichier de sortie existe déjà : {output_path}"
            " (utilisez -f pour forcer).",
            file=sys.stderr,
        )
        return EXIT_ERROR

    # Chaîne de responsabilité : on essaie chaque convertisseur capable dans
    # l'ordre jusqu'au premier succès.
    last_error: ConversionError | None = None
    placeholder_error: ConversionError | None = None
    for converter in get_converters(file_format):
        try:
            converter.convert(input_path, output_path)
        except ConversionError as exc:
            if exc.placeholder:
                # Placeholder écrit mais aucune conversion réelle : on le
                # mémorise à part pour ne jamais afficher de faux succès.
                # Le fallback est toujours le dernier de la chaîne : aucun
                # autre convertisseur ne pourra réussir après lui.
                placeholder_error = exc
            else:
                last_error = exc
            continue
        except Exception as exc:  # noqa: BLE001 — défense volontaire
            # Défense en profondeur : une exception inattendue d'un
            # convertisseur ne doit jamais produire de traceback brutal ;
            # on l'encapsule et on passe au convertisseur suivant.
            last_error = ConversionError(
                input_path, converter.name, f"erreur inattendue : {exc}"
            )
            continue
        print(f"Conversion réussie : {output_path} (via {converter.name})")
        return EXIT_OK

    if placeholder_error is not None:
        print(
            f"Conversion non disponible pour ce format ({file_format.value}) : "
            "aucun convertisseur n'a pu convertir ce fichier. "
            f"Fichier placeholder créé : {output_path}",
            file=sys.stderr,
        )
        return EXIT_UNAVAILABLE

    detail = (
        str(last_error) if last_error is not None else "aucun convertisseur capable"
    )
    print(
        f"Erreur : échec de la conversion de {input_path} : {detail}",
        file=sys.stderr,
    )
    return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
