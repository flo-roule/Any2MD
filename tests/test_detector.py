"""Tests du détecteur de format (any2md/detector.py).

Écrits en TDD depuis les critères d'acceptation du Lot 1.
"""

from pathlib import Path

import pytest

from any2md.detector import EXTENSION_MAP, FileFormat, detect_format


class TestFileFormatEnum:
    """L'enum FileFormat expose tous les formats requis par le lot."""

    @pytest.mark.parametrize(
        "member",
        [
            "DOCX",
            "DOC",
            "ODT",
            "PPTX",
            "XLSX",
            "PDF",
            "RTF",
            "HTML",
            "EPUB",
            "LATEX",
            "RST",
            "ASCIIDOC",
            "ORG",
            "CSV",
            "JSON",
            "XML",
            "IMAGE",
            "AUDIO",
            "TEXT",
            "MARKDOWN",
            "UNKNOWN",
        ],
    )
    def test_required_members_exist(self, member: str) -> None:
        assert hasattr(FileFormat, member), f"FileFormat.{member} manquant"

    def test_values_are_lowercase_strings(self) -> None:
        """La CLI affiche 'Format détecté : docx' -> valeurs en minuscules."""
        assert FileFormat.DOCX.value == "docx"
        assert FileFormat.UNKNOWN.value == "unknown"
        assert FileFormat.MARKDOWN.value == "markdown"

    def test_exactly_21_members(self) -> None:
        """FileFormat doit contenir exactement les 21 formats du lot."""
        assert len(FileFormat) == 21


class TestExtensionMap:
    """La table EXTENSION_MAP couvre les extensions spécifiées."""

    def test_exactly_30_keys(self) -> None:
        """EXTENSION_MAP doit contenir exactement les 30 extensions du lot."""
        assert len(EXTENSION_MAP) == 30

    @pytest.mark.parametrize(
        "extension,expected",
        [
            (".docx", FileFormat.DOCX),
            (".doc", FileFormat.DOC),
            (".odt", FileFormat.ODT),
            (".pptx", FileFormat.PPTX),
            (".xlsx", FileFormat.XLSX),
            (".pdf", FileFormat.PDF),
            (".rtf", FileFormat.RTF),
            (".html", FileFormat.HTML),
            (".htm", FileFormat.HTML),
            (".epub", FileFormat.EPUB),
            (".tex", FileFormat.LATEX),
            (".rst", FileFormat.RST),
            (".adoc", FileFormat.ASCIIDOC),
            (".org", FileFormat.ORG),
            (".csv", FileFormat.CSV),
            (".json", FileFormat.JSON),
            (".xml", FileFormat.XML),
            (".txt", FileFormat.TEXT),
            (".md", FileFormat.MARKDOWN),
            (".markdown", FileFormat.MARKDOWN),
            (".png", FileFormat.IMAGE),
            (".jpg", FileFormat.IMAGE),
            (".jpeg", FileFormat.IMAGE),
            (".gif", FileFormat.IMAGE),
            (".bmp", FileFormat.IMAGE),
            (".webp", FileFormat.IMAGE),
            (".mp3", FileFormat.AUDIO),
            (".wav", FileFormat.AUDIO),
            (".m4a", FileFormat.AUDIO),
            (".flac", FileFormat.AUDIO),
        ],
    )
    def test_extension_mapping(self, extension: str, expected: FileFormat) -> None:
        assert EXTENSION_MAP[extension] is expected


class TestDetectFormat:
    """detect_format(path) retourne le format basé sur le suffixe."""

    @pytest.mark.parametrize(
        "filename,expected",
        [
            ("document.docx", FileFormat.DOCX),
            ("document.doc", FileFormat.DOC),
            ("document.odt", FileFormat.ODT),
            ("slides.pptx", FileFormat.PPTX),
            ("budget.xlsx", FileFormat.XLSX),
            ("rapport.pdf", FileFormat.PDF),
            ("note.rtf", FileFormat.RTF),
            ("page.html", FileFormat.HTML),
            ("page.htm", FileFormat.HTML),
            ("livre.epub", FileFormat.EPUB),
            ("these.tex", FileFormat.LATEX),
            ("doc.rst", FileFormat.RST),
            ("doc.adoc", FileFormat.ASCIIDOC),
            ("notes.org", FileFormat.ORG),
            ("data.csv", FileFormat.CSV),
            ("data.json", FileFormat.JSON),
            ("data.xml", FileFormat.XML),
            ("lisez-moi.txt", FileFormat.TEXT),
            ("readme.md", FileFormat.MARKDOWN),
            ("readme.markdown", FileFormat.MARKDOWN),
            ("photo.png", FileFormat.IMAGE),
            ("photo.jpg", FileFormat.IMAGE),
            ("photo.jpeg", FileFormat.IMAGE),
            ("anim.gif", FileFormat.IMAGE),
            ("image.bmp", FileFormat.IMAGE),
            ("image.webp", FileFormat.IMAGE),
            ("son.mp3", FileFormat.AUDIO),
            ("son.wav", FileFormat.AUDIO),
            ("son.m4a", FileFormat.AUDIO),
            ("son.flac", FileFormat.AUDIO),
        ],
    )
    def test_known_extensions(self, filename: str, expected: FileFormat) -> None:
        assert detect_format(Path(filename)) is expected

    @pytest.mark.parametrize(
        "filename,expected",
        [
            ("document.DOCX", FileFormat.DOCX),
            ("document.Docx", FileFormat.DOCX),
            ("document.PDF", FileFormat.PDF),
            ("document.Pdf", FileFormat.PDF),
            ("README.MD", FileFormat.MARKDOWN),
            ("PHOTO.JPG", FileFormat.IMAGE),
            ("SON.MP3", FileFormat.AUDIO),
            ("DATA.CSV", FileFormat.CSV),
            ("PAGE.HTML", FileFormat.HTML),
        ],
    )
    def test_case_insensitive(self, filename: str, expected: FileFormat) -> None:
        """La détection est insensible à la casse, avec le format EXACT attendu."""
        assert detect_format(Path(filename)) is expected

    def test_unknown_extension(self) -> None:
        """Critère 1.3 : fichier.xyz -> UNKNOWN."""
        assert detect_format(Path("fichier.xyz")) is FileFormat.UNKNOWN

    def test_no_extension(self) -> None:
        assert detect_format(Path("Makefile")) is FileFormat.UNKNOWN

    def test_hidden_file_without_extension(self) -> None:
        assert detect_format(Path(".gitignore")) is FileFormat.UNKNOWN

    def test_return_type_is_fileformat(self) -> None:
        result = detect_format(Path("a.docx"))
        assert isinstance(result, FileFormat)
