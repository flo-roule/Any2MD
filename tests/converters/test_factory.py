"""Tests de la factory any2md/converters/__init__.py (Lot 2).

get_converters(format) : chaîne de responsabilité ordonnée —
MarkItDown d'abord, Fallback toujours présent en dernier.
"""

import pytest

from any2md.converters import _converters, get_converters, markitdown_conv
from any2md.converters.base import BaseConverter
from any2md.detector import FileFormat


class TestConverterChain:
    def test_default_chain_order(self) -> None:
        """La chaîne par défaut : MarkItDown d'abord, Fallback en dernier."""
        names = [c.name for c in _converters]
        assert names == ["markitdown", "fallback"]

    def test_returns_base_converters(self) -> None:
        for fmt in FileFormat:
            converters = get_converters(fmt)
            assert converters, f"aucun convertisseur pour {fmt}"
            for converter in converters:
                assert isinstance(converter, BaseConverter)

    def test_fallback_always_last(self) -> None:
        for fmt in FileFormat:
            converters = get_converters(fmt)
            assert converters[-1].name == "fallback"

    def test_docx_chain_markitdown_first(self) -> None:
        pytest.importorskip("markitdown", exc_type=ImportError)
        names = [c.name for c in get_converters(FileFormat.DOCX)]
        assert names == ["markitdown", "fallback"]

    def test_text_chain_excludes_markitdown(self) -> None:
        """TEXT/MARKDOWN ne sont pas gérés par MarkItDownConverter."""
        names = [c.name for c in get_converters(FileFormat.TEXT)]
        assert names == ["fallback"]
        names = [c.name for c in get_converters(FileFormat.MARKDOWN)]
        assert names == ["fallback"]

    def test_unknown_chain_fallback_only(self) -> None:
        names = [c.name for c in get_converters(FileFormat.UNKNOWN)]
        assert names == ["fallback"]

    def test_import_error_leaves_fallback_only(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Critère 2.8 : markitdown non importable -> chaîne réduite au fallback."""
        monkeypatch.setattr(markitdown_conv, "_load_markitdown", lambda: None)
        for fmt in FileFormat:
            names = [c.name for c in get_converters(fmt)]
            assert names == ["fallback"]
