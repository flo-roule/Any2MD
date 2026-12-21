"""Socle des convertisseurs Any2MD (Lot 2).

Définit l'exception ConversionError et la classe abstraite BaseConverter
que tous les convertisseurs de la chaîne implémentent.
Stdlib uniquement (abc, pathlib).
"""

from abc import ABC, abstractmethod
from pathlib import Path

from any2md.detector import FileFormat


class ConversionError(Exception):
    """Échec de conversion d'un fichier par un convertisseur.

    Attributs :
        input_path : chemin du fichier source qui a échoué.
        converter_name : nom du convertisseur responsable de l'échec.
    """

    def __init__(self, input_path: Path, converter_name: str, message: str) -> None:
        self.input_path = input_path
        self.converter_name = converter_name
        self.message = message
        super().__init__(
            f"[{converter_name}] Échec de conversion de {input_path} : {message}"
        )


class BaseConverter(ABC):
    """Contrat commun des convertisseurs de la chaîne de responsabilité."""

    name: str = ""

    @abstractmethod
    def can_handle(self, file_format: FileFormat) -> bool:
        """Retourne True si ce convertisseur sait traiter ce format."""

    @abstractmethod
    def convert(self, input_path: Path, output_path: Path) -> str:
        """Convertit input_path vers output_path.

        Retourne str(output_path) en cas de succès.
        Lève ConversionError en cas d'échec.
        """
