"""Point d'entrée CLI d'Any2MD.

Lot 1 — fondations : parsing des arguments (argparse), appel du détecteur
de format, gestion des codes de retour. La conversion elle-même arrive au
Lot 2.

Codes de retour :
    0 — succès (détection effectuée)
    5 — fichier d'entrée introuvable
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from any2md import __version__
from any2md.detector import detect_format

EXIT_OK = 0
EXIT_FILE_NOT_FOUND = 5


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

    if args.output is not None or args.force:
        print(
            "Note : options -o/-f ignorées (conversion implémentée au Lot 2).",
            file=sys.stderr,
        )

    file_format = detect_format(input_path)
    print(f"Format détecté : {file_format.value}")

    # Lot 2 implémentera la conversion proprement dite.
    print("Conversion non encore implémentée (Lot 2).")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
