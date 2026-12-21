"""Tests de any2md/converters/markitdown_conv.py (Lot 2).

MarkItDownConverter : prioritaire dans la chaîne, import paresseux/protégé
(can_handle False si markitdown non importable), convert() qui écrit
result.text_content et encapsule toute erreur dans ConversionError.
"""

import sys
from pathlib import Path

import pytest

from any2md.converters import markitdown_conv
from any2md.converters.base import ConversionError
from any2md.converters.markitdown_conv import MarkItDownConverter
from any2md.detector import FileFormat

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"

ALL_FORMATS = list(FileFormat)


class _FailingMarkItDown:
    """Double de MarkItDown dont convert() échoue toujours."""

    def convert(self, source: str) -> object:
        raise RuntimeError("boom markitdown")


class TestCanHandle:
    def test_name(self) -> None:
        assert MarkItDownConverter.name == "markitdown"

    def test_supported_set(self) -> None:
        """L'ensemble SUPPORTED est exact (assertion indépendante de markitdown)."""
        assert MarkItDownConverter.SUPPORTED == {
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

    def test_supported_formats(self) -> None:
        """can_handle True pour les formats supportés (nécessite markitdown).

        exc_type=ImportError : on skip si markitdown est absent MAIS aussi
        s'il est présent sans être importable (pytest>=9.1 ne skip par
        défaut que sur ModuleNotFoundError).
        """
        pytest.importorskip("markitdown", exc_type=ImportError)
        converter = MarkItDownConverter()
        for fmt in MarkItDownConverter.SUPPORTED:
            assert converter.can_handle(fmt) is True

    def test_unsupported_formats(self) -> None:
        converter = MarkItDownConverter()
        for fmt in (
            FileFormat.TEXT,
            FileFormat.MARKDOWN,
            FileFormat.LATEX,
            FileFormat.RST,
            FileFormat.ASCIIDOC,
            FileFormat.ORG,
            FileFormat.UNKNOWN,
        ):
            assert converter.can_handle(fmt) is False

    def test_import_error_makes_can_handle_false_for_all(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Critère 2.8 : markitdown non importable -> can_handle False pour tout."""
        monkeypatch.setattr(markitdown_conv, "_load_markitdown", lambda: None)
        converter = MarkItDownConverter()
        for fmt in ALL_FORMATS:
            assert converter.can_handle(fmt) is False

    def test_real_import_error_returns_none(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Le vrai chemin ImportError de _load_markitdown retourne None."""
        monkeypatch.setitem(sys.modules, "markitdown", None)
        assert markitdown_conv._load_markitdown() is None


class TestConvert:
    def test_convert_docx_fixture(self, tmp_path: Path) -> None:
        """Critère 2.2 (niveau convertisseur) : docx -> md non vide."""
        pytest.importorskip("markitdown", exc_type=ImportError)
        converter = MarkItDownConverter()
        output = tmp_path / "sample.md"
        result = converter.convert(FIXTURES / "sample.docx", output)
        assert result == str(output)
        content = output.read_text(encoding="utf-8")
        assert content.strip() != ""
        assert "Bonjour Any2MD" in content

    def test_convert_returns_str_output_path(self, tmp_path: Path) -> None:
        pytest.importorskip("markitdown", exc_type=ImportError)
        converter = MarkItDownConverter()
        output = tmp_path / "out.md"
        result = converter.convert(FIXTURES / "sample.docx", output)
        assert isinstance(result, str)
        assert result == str(output)

    def test_convert_failure_raises_conversion_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Toute exception de MarkItDown -> ConversionError avec message d'origine."""
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _FailingMarkItDown
        )
        converter = MarkItDownConverter()
        source = tmp_path / "fichier.docx"
        source.touch()
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, tmp_path / "out.md")
        err = excinfo.value
        assert err.converter_name == "markitdown"
        assert err.input_path == source
        assert "boom markitdown" in str(err)

    def test_convert_without_markitdown_raises_conversion_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(markitdown_conv, "_load_markitdown", lambda: None)
        converter = MarkItDownConverter()
        source = tmp_path / "fichier.docx"
        source.touch()
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, tmp_path / "out.md")
        assert excinfo.value.converter_name == "markitdown"

    def test_convert_empty_docx_raises_conversion_error(self, tmp_path: Path) -> None:
        """Un docx vide fait échouer MarkItDown -> ConversionError (pas d'exception brute)."""
        pytest.importorskip("markitdown", exc_type=ImportError)
        converter = MarkItDownConverter()
        source = tmp_path / "vide.docx"
        source.touch()
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, tmp_path / "out.md")
        assert excinfo.value.converter_name == "markitdown"
        assert excinfo.value.input_path == source


def _install_broken_markitdown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Installe un faux paquet markitdown qui lève ValueError à l'import."""
    fake_dir = tmp_path / "fakepkg"
    fake_dir.mkdir()
    (fake_dir / "markitdown.py").write_text(
        'raise ValueError("markitdown cassé")\n', encoding="utf-8"
    )
    monkeypatch.syspath_prepend(str(fake_dir))
    monkeypatch.delitem(sys.modules, "markitdown", raising=False)


class TestBrokenMarkItDown:
    """Bug #5 : un markitdown installé mais cassé ne doit pas faire crasher la chaîne."""

    def test_load_returns_none_on_value_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_broken_markitdown(tmp_path, monkeypatch)
        assert markitdown_conv._load_markitdown() is None

    def test_can_handle_false_without_crash(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_broken_markitdown(tmp_path, monkeypatch)
        converter = MarkItDownConverter()
        for fmt in FileFormat:
            assert converter.can_handle(fmt) is False

    def test_chain_falls_back_to_fallback(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_broken_markitdown(tmp_path, monkeypatch)
        from any2md.converters import get_converters

        names = [c.name for c in get_converters(FileFormat.DOCX)]
        assert names == ["fallback"]

    def test_convert_raises_conversion_error_not_value_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _install_broken_markitdown(tmp_path, monkeypatch)
        converter = MarkItDownConverter()
        source = tmp_path / "fichier.docx"
        source.touch()
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, tmp_path / "out.md")
        assert excinfo.value.converter_name == "markitdown"
