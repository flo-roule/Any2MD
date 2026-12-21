"""Tests de any2md/converters/base.py (Lot 2).

ConversionError : attributs input_path / converter_name + message clair.
BaseConverter : classe abstraite (ABC) avec name, can_handle(), convert().
"""

from pathlib import Path

import pytest

from any2md.converters.base import BaseConverter, ConversionError
from any2md.detector import FileFormat


class TestConversionError:
    """ConversionError expose input_path, converter_name et un message clair."""

    def test_attributes(self) -> None:
        err = ConversionError(Path("source.docx"), "markitdown", "fichier corrompu")
        assert err.input_path == Path("source.docx")
        assert err.converter_name == "markitdown"

    def test_message_mentions_context(self) -> None:
        err = ConversionError(Path("source.docx"), "markitdown", "fichier corrompu")
        text = str(err)
        assert "markitdown" in text
        assert "source.docx" in text
        assert "fichier corrompu" in text

    def test_is_exception(self) -> None:
        assert issubclass(ConversionError, Exception)

    def test_raise_and_catch(self) -> None:
        with pytest.raises(ConversionError) as excinfo:
            raise ConversionError(Path("a.pdf"), "fallback", "illisible")
        assert excinfo.value.input_path == Path("a.pdf")
        assert excinfo.value.converter_name == "fallback"

    def test_placeholder_defaults_to_false(self) -> None:
        """Rétrocompatibilité : sans le paramètre, placeholder vaut False."""
        err = ConversionError(Path("a.pdf"), "fallback", "illisible")
        assert err.placeholder is False

    def test_placeholder_flag_true(self) -> None:
        err = ConversionError(
            Path("a.pdf"), "fallback", "format non convertissable", placeholder=True
        )
        assert err.placeholder is True


class _DummyConverter(BaseConverter):
    """Convertisseur minimal pour tester le contrat de BaseConverter."""

    name = "dummy"

    def can_handle(self, file_format: FileFormat) -> bool:
        return file_format is FileFormat.TEXT

    def convert(self, input_path: Path, output_path: Path) -> str:
        output_path.write_text("contenu", encoding="utf-8")
        return str(output_path)


class TestBaseConverter:
    """BaseConverter est une ABC : instanciation directe impossible."""

    def test_cannot_instantiate_abstract_class(self) -> None:
        with pytest.raises(TypeError):
            BaseConverter()  # type: ignore[instantiation]

    def test_subclass_must_implement_abstract_methods(self) -> None:
        class Incomplete(BaseConverter):
            name = "incomplete"

        with pytest.raises(TypeError):
            Incomplete()  # type: ignore[instantiation]

    def test_dummy_subclass_honors_contract(self, tmp_path: Path) -> None:
        converter = _DummyConverter()
        assert converter.name == "dummy"
        assert converter.can_handle(FileFormat.TEXT) is True
        assert converter.can_handle(FileFormat.PDF) is False
        output = tmp_path / "out.md"
        result = converter.convert(tmp_path / "in.txt", output)
        assert result == str(output)
        assert output.read_text(encoding="utf-8") == "contenu"

    def test_name_is_class_attribute(self) -> None:
        assert isinstance(BaseConverter.name, str)
