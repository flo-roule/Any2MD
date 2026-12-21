"""Factory de convertisseurs (Lot 2) — chaîne de responsabilité.

get_converters(format) retourne les convertisseurs capables de traiter le
format, dans l'ordre : MarkItDown d'abord (prioritaire), Fallback maison
toujours présent en dernier recours.
"""

from any2md.converters.base import BaseConverter
from any2md.converters.fallback import FallbackConverter
from any2md.converters.markitdown_conv import MarkItDownConverter
from any2md.detector import FileFormat

_converters: list[BaseConverter] = [MarkItDownConverter(), FallbackConverter()]


def get_converters(file_format: FileFormat) -> list[BaseConverter]:
    """Retourne les convertisseurs capables, dans l'ordre de la chaîne."""
    return [converter for converter in _converters if converter.can_handle(file_format)]
