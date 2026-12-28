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
        placeholder : True si le convertisseur a écrit un fichier
            placeholder (conversion non disponible pour ce format) au lieu
            de convertir réellement. La CLI affiche alors un message
            honnête et retourne le code 3 au lieu d'un faux succès.
            Défaut False (rétrocompatible).
    """

    def __init__(
        self,
        input_path: Path,
        converter_name: str,
        message: str,
        placeholder: bool = False,
    ) -> None:
        self.input_path = input_path
        self.converter_name = converter_name
        self.message = message
        self.placeholder = placeholder
        super().__init__(
            f"[{converter_name}] Échec de conversion de {input_path} : {message}"
        )


def aucun_texte(input_path: Path, contenu: str) -> bool:
    """True si une source non vide n'a donné aucun texte : ce n'est pas une réussite.

    Une source de 0 octet peut légitimement donner un résultat vide.
    """
    return not contenu.strip() and input_path.stat().st_size > 0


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
