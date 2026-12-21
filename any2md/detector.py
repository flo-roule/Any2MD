"""Détection du format d'un fichier à partir de son extension.

Lot 1 — fondations : enum FileFormat + table EXTENSION_MAP + detect_format().
Stdlib uniquement (enum, pathlib).
"""

from enum import Enum
from pathlib import Path


class FileFormat(Enum):
    """Formats de fichiers reconnus par Any2MD.

    La valeur de chaque membre est la chaîne affichée par le CLI
    (ex. "Format détecté : docx").
    """

    DOCX = "docx"
    DOC = "doc"
    ODT = "odt"
    PPTX = "pptx"
    XLSX = "xlsx"
    PDF = "pdf"
    RTF = "rtf"
    HTML = "html"
    EPUB = "epub"
    LATEX = "latex"
    RST = "rst"
    ASCIIDOC = "asciidoc"
    ORG = "org"
    CSV = "csv"
    JSON = "json"
    XML = "xml"
    IMAGE = "image"
    AUDIO = "audio"
    TEXT = "text"
    MARKDOWN = "markdown"
    UNKNOWN = "unknown"


EXTENSION_MAP: dict[str, FileFormat] = {
    ".docx": FileFormat.DOCX,
    ".doc": FileFormat.DOC,
    ".odt": FileFormat.ODT,
    ".pptx": FileFormat.PPTX,
    ".xlsx": FileFormat.XLSX,
    ".pdf": FileFormat.PDF,
    ".rtf": FileFormat.RTF,
    ".html": FileFormat.HTML,
    ".htm": FileFormat.HTML,
    ".epub": FileFormat.EPUB,
    ".tex": FileFormat.LATEX,
    ".rst": FileFormat.RST,
    ".adoc": FileFormat.ASCIIDOC,
    ".org": FileFormat.ORG,
    ".csv": FileFormat.CSV,
    ".json": FileFormat.JSON,
    ".xml": FileFormat.XML,
    ".txt": FileFormat.TEXT,
    ".md": FileFormat.MARKDOWN,
    ".markdown": FileFormat.MARKDOWN,
    ".png": FileFormat.IMAGE,
    ".jpg": FileFormat.IMAGE,
    ".jpeg": FileFormat.IMAGE,
    ".gif": FileFormat.IMAGE,
    ".bmp": FileFormat.IMAGE,
    ".webp": FileFormat.IMAGE,
    ".mp3": FileFormat.AUDIO,
    ".wav": FileFormat.AUDIO,
    ".m4a": FileFormat.AUDIO,
    ".flac": FileFormat.AUDIO,
}


def detect_format(path: Path) -> FileFormat:
    """Retourne le format du fichier basé sur son suffixe.

    La comparaison est insensible à la casse. Retourne FileFormat.UNKNOWN
    si le suffixe est absent de EXTENSION_MAP (ou si le fichier n'a pas
    d'extension).

    Limites connues (comportement assumé pour le Lot 1, basé sur
    ``Path.suffix`` qui ne considère que le DERNIER suffixe) :
    - Extensions composées : ``archive.tar.gz`` -> seul ``.gz`` est
      considéré, absent de la table -> UNKNOWN.
    - Fichier caché nommé exactement ``.docx`` (ou toute extension seule
      précédée d'un point) : ``Path.suffix`` est vide -> UNKNOWN.
    Une détection par MIME type / contenu sera étudiée dans un lot ultérieur.
    """
    suffix = path.suffix.lower()
    return EXTENSION_MAP.get(suffix, FileFormat.UNKNOWN)
