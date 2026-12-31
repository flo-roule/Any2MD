"""Convertisseur basé sur MarkItDown (Lot 2) — prioritaire dans la chaîne.

L'import de markitdown est paresseux et protégé : si le paquet n'est pas
importable, can_handle() retourne False pour tout format et la chaîne de
responsabilité bascule sur les convertisseurs suivants (fallback maison).
"""

from pathlib import Path
from typing import Any, ClassVar

from any2md.converters.base import BaseConverter, ConversionError, aucun_texte
from any2md.detector import FileFormat


def _load_markitdown() -> Any | None:
    """Importe paresseusement la classe MarkItDown.

    Retourne None si markitdown n'est pas importable OU est cassé
    (ImportError, mais aussi ValueError/OSError/etc. levés à l'import :
    on attrape Exception pour ne jamais propager un traceback brut).
    Fonction module-level volontairement : les tests la remplacent par
    monkeypatch pour simuler une absence ou une panne de markitdown.
    """
    try:
        from markitdown import MarkItDown
    except Exception:  # noqa: BLE001 — import cassé = markitdown indisponible
        return None
    return MarkItDown


class MarkItDownConverter(BaseConverter):
    """Convertisseur universel s'appuyant sur le paquet markitdown."""

    name = "markitdown"

    SUPPORTED: ClassVar[set[FileFormat]] = {
        FileFormat.DOCX,
        FileFormat.DOC,
        FileFormat.ODT,
        FileFormat.PPTX,
        FileFormat.XLSX,
        FileFormat.PDF,
        FileFormat.RTF,
        FileFormat.HTML,
        FileFormat.EPUB,
        FileFormat.CSV,
        FileFormat.JSON,
        FileFormat.XML,
        FileFormat.IMAGE,
        FileFormat.AUDIO,
    }

    def can_handle(self, file_format: FileFormat) -> bool:
        """True si le format est supporté ET markitdown importable."""
        if file_format not in self.SUPPORTED:
            return False
        return _load_markitdown() is not None

    def convert(self, input_path: Path, output_path: Path) -> str:
        """Convertit via MarkItDown et écrit result.text_content en UTF-8.

        Toute exception est encapsulée dans ConversionError en conservant
        le message d'origine. Un résultat sans texte (image sans exiftool,
        PDF scanné…) est un échec : rien n'est écrit, la chaîne continue.
        """
        markitdown_cls = _load_markitdown()
        if markitdown_cls is None:
            raise ConversionError(
                input_path, self.name, "le paquet markitdown n'est pas importable"
            )
        try:
            result = markitdown_cls().convert(str(input_path))
            if aucun_texte(input_path, result.text_content):
                raise ConversionError(input_path, self.name, "aucun texte produit")
            output_path.write_text(result.text_content, encoding="utf-8")
        except ConversionError:
            raise
        except Exception as exc:
            raise ConversionError(input_path, self.name, str(exc)) from exc
        return str(output_path)
