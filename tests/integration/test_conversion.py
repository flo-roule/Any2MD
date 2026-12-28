"""Tests d'intégration CLI de la conversion (Lot 2, critères 2.1 à 2.10).

Exécute any2md.cli.main() de bout en bout sur des copies de fixtures.
"""

import os
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from any2md.cli import main
from any2md.converters import markitdown_conv
from any2md.converters.base import ConversionError
from any2md.converters.fallback import FallbackConverter
from any2md.converters.markitdown_conv import MarkItDownConverter
from any2md.detector import FileFormat
from tests.pdf_utils import ecrire_pdf

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def run_cli(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    argv: Sequence[str],
) -> tuple[int, str, str]:
    """Exécute main() avec les arguments donnés et capture les sorties."""
    monkeypatch.setattr(sys, "argv", ["any2md", *argv])
    code = main()
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _copy(fixture_name: str, tmp_path: Path) -> Path:
    dest = tmp_path / fixture_name
    shutil.copyfile(FIXTURES / fixture_name, dest)
    return dest


class _FailingMarkItDown:
    """Double de MarkItDown dont convert() échoue toujours."""

    def convert(self, source: str) -> object:
        raise RuntimeError("panne markitdown simulée")


class TestTxtConversion:
    """Critère 2.1 : txt -> md, contenu identique."""

    def test_txt_to_md_identical(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.txt", tmp_path)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert err == ""
        assert "Format détecté : text" in out
        output = tmp_path / "sample.md"
        assert f"Conversion réussie : {output}" in out
        assert output.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")


class TestDocxConversion:
    """Critère 2.2 : docx -> md non vide via MarkItDown."""

    def test_docx_to_md_via_markitdown(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        pytest.importorskip("markitdown", exc_type=ImportError)
        source = _copy("sample.docx", tmp_path)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert err == ""
        assert "Format détecté : docx" in out
        assert "(via markitdown)" in out
        output = tmp_path / "sample.md"
        content = output.read_text(encoding="utf-8")
        assert content.strip() != ""
        assert "Bonjour Any2MD" in content


class TestPdfConversion:
    """Conversion PDF via markitdown (verrou packaging : extra [pdf]/[all]).

    Sans les extras markitdown, le PDF bascule silencieusement sur le
    fallback (placeholder) : ce test le détecte en exigeant « via markitdown ».
    """

    def test_pdf_to_md_via_markitdown(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        pytest.importorskip("markitdown", exc_type=ImportError)
        pytest.importorskip("pdfminer", exc_type=ImportError)
        source = ecrire_pdf(tmp_path / "sample.pdf")
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert err == ""
        assert "Format détecté : pdf" in out
        assert "(via markitdown)" in out
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "Bonjour PDF Any2MD" in content


class TestUnknownFormat:
    """Format inconnu -> placeholder écrit + code 3 (EXIT_UNAVAILABLE),
    message clair sur stderr, JAMAIS de faux « Conversion réussie »."""

    def test_unknown_placeholder(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = tmp_path / "mystere.xyz"
        source.write_text("contenu quelconque", encoding="utf-8")
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 3
        assert "Format détecté : unknown" in out
        assert "Conversion réussie" not in out
        assert "Conversion non disponible pour ce format (unknown)" in err
        assert "aucun convertisseur" in err
        assert f"Fichier placeholder créé : {tmp_path / 'mystere.md'}" in err
        # Le fichier placeholder est bien créé, avec son contenu.
        content = (tmp_path / "mystere.md").read_text(encoding="utf-8")
        assert "# mystere.xyz" in content
        assert "unknown" in content
        assert "Conversion non disponible" in content


class TestFallbackConversionsViaCli:
    """Critères 2.4/2.5/2.6 au niveau CLI : conversions maison quand
    MarkItDown n'est pas disponible (mock d'import en échec)."""

    @pytest.fixture(autouse=True)
    def _no_markitdown(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(markitdown_conv, "_load_markitdown", lambda: None)

    def test_csv_table(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.csv", tmp_path)
        code, out, _ = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert "(via fallback)" in out
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "| nom | description | prix |" in content
        assert "| --- | --- | --- |" in content
        assert "FRUIT \\| frais" in content

    def test_json_tree(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.json", tmp_path)
        code, out, _ = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert "(via fallback)" in out
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "- **projet** : Any2MD" in content
        assert "- **auteurs** :" in content
        assert "  - **nom** : Alice" in content

    def test_html_conversion(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.html", tmp_path)
        code, out, _ = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert "(via fallback)" in out
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "# Titre principal" in content
        assert "- Premier élément" in content
        assert "[Example](https://example.com)" in content
        assert "ignore-moi" not in content
        assert "alert" not in content


class TestMarkItDownFailure:
    """MarkItDown en échec -> bascule sur le fallback.

    Vraie conversion maison (csv) : code 0. Placeholder (docx) : code 3,
    pas 1 — l'échec markitdown ne doit pas masquer le cas « non disponible ».
    """

    def test_fallback_after_markitdown_failure(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _FailingMarkItDown
        )
        source = _copy("sample.csv", tmp_path)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert err == ""
        assert "(via fallback)" in out
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "| nom | description | prix |" in content

    def test_fallback_placeholder_after_markitdown_failure(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Docx + MarkItDown en panne -> placeholder maison, code 3 (pas 1)."""
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _FailingMarkItDown
        )
        source = _copy("sample.docx", tmp_path)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 3
        assert "Conversion réussie" not in out
        assert "Conversion non disponible pour ce format (docx)" in err
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "# sample.docx" in content
        assert "(docx)" in content


class TestMarkItDownNotImportable:
    """Critère 2.8 : markitdown non importable (mock) -> can_handle False,
    la chaîne fonctionne sans lui. Sur un docx, le fallback ne sait pas
    convertir : placeholder écrit + code 3, pas de faux succès."""

    def test_chain_works_without_markitdown(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(markitdown_conv, "_load_markitdown", lambda: None)
        converter = MarkItDownConverter()
        for fmt in FileFormat:
            assert converter.can_handle(fmt) is False

        source = _copy("sample.docx", tmp_path)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 3
        assert "Conversion réussie" not in out
        assert "Conversion non disponible pour ce format (docx)" in err
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "# sample.docx" in content


class TestExistingOutput:
    """Critère 2.9 : sortie existante sans -f -> refus code 1, fichier intact."""

    def test_existing_output_refused_without_force(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.txt", tmp_path)
        output = tmp_path / "sample.md"
        output.write_text("ANCIEN CONTENU", encoding="utf-8")
        code, _out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 1
        assert f"Erreur : le fichier de sortie existe déjà : {output}" in err
        assert "-f" in err
        assert output.read_text(encoding="utf-8") == "ANCIEN CONTENU"

    def test_existing_output_overwritten_with_force(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.txt", tmp_path)
        output = tmp_path / "sample.md"
        output.write_text("ANCIEN CONTENU", encoding="utf-8")
        code, _out, err = run_cli(capsys, monkeypatch, [str(source), "-f"])
        assert code == 0
        assert err == ""
        assert output.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")


class TestOutputOption:
    """Critère 2.10 : -o écrit au chemin demandé."""

    def test_output_option_writes_requested_path(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.txt", tmp_path)
        target = tmp_path / "sortie" / "personnalise.md"
        target.parent.mkdir()
        code, out, err = run_cli(capsys, monkeypatch, [str(source), "-o", str(target)])
        assert code == 0
        assert err == ""
        assert f"Conversion réussie : {target}" in out
        assert target.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
        # Le chemin par défaut n'a pas été écrit
        assert not (tmp_path / "sample.md").exists()


class TestIdenticalOutput:
    """Sortie identique à la source -> code 1, même avec -f."""

    def test_markdown_input_default_output_is_source(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.md", tmp_path)
        code, _, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 1
        assert "identique au fichier source" in err

    def test_output_option_pointing_to_source(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = _copy("sample.txt", tmp_path)
        code, _, err = run_cli(
            capsys, monkeypatch, [str(source), "-o", str(source), "-f"]
        )
        assert code == 1
        assert "identique au fichier source" in err
        # Le fichier source n'a pas été touché
        assert source.read_text(encoding="utf-8") == (
            FIXTURES / "sample.txt"
        ).read_text(encoding="utf-8")


class TestAllConvertersFail:
    """Tous les convertisseurs échouent -> code 1 + détail de la dernière erreur."""

    def test_all_fail_returns_1(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _FailingMarkItDown
        )

        def _fail_convert(
            self: FallbackConverter, input_path: Path, output_path: Path
        ) -> str:
            raise ConversionError(input_path, "fallback", "erreur maison simulée")

        monkeypatch.setattr(FallbackConverter, "convert", _fail_convert)
        source = _copy("sample.txt", tmp_path)
        code, _out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 1
        assert "erreur maison simulée" in err
        assert not (tmp_path / "sample.md").exists()


class TestHardlinkOutput:
    """Bug #6 : une sortie qui est un hardlink de la source ne doit pas l'écraser."""

    def test_hardlink_output_refused(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        source = tmp_path / "data.csv"
        original = "a,b\n1,2\n"
        source.write_text(original, encoding="utf-8")
        piege = tmp_path / "piege.md"
        os.link(source, piege)  # même inode, chemin différent
        code, _out, err = run_cli(
            capsys, monkeypatch, [str(source), "-o", str(piege), "-f"]
        )
        assert code == 1
        assert "identique au fichier source" in err
        # La source (et donc le hardlink) n'a pas été écrasée
        assert source.read_text(encoding="utf-8") == original
        assert piege.read_text(encoding="utf-8") == original


class TestCaseInsensitiveIdentity:
    """Bug #11 : sur un FS insensible à la casse, note.MD et note.md sont identiques."""

    def test_normcase_identity_detected(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Simule un FS insensible à la casse (Windows/macOS) sous Linux.
        monkeypatch.setattr("any2md.cli.normcase", lambda p: p.lower())
        source = tmp_path / "note.txt"
        source.write_text("contenu", encoding="utf-8")
        code, _out, err = run_cli(
            capsys, monkeypatch, [str(source), "-o", str(tmp_path / "NOTE.TXT")]
        )
        assert code == 1
        assert "identique au fichier source" in err
        assert source.read_text(encoding="utf-8") == "contenu"


class TestUnexpectedConverterError:
    """Bug #5 (défense en profondeur) : exception générique inattendue d'un convertisseur."""

    def test_unexpected_error_passes_to_next_converter(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Une exception brute (non ConversionError) passe au convertisseur suivant."""

        def _boom(
            self: MarkItDownConverter, input_path: Path, output_path: Path
        ) -> str:
            raise ValueError("erreur inattendue markitdown")

        monkeypatch.setattr(MarkItDownConverter, "convert", _boom)
        source = _copy("sample.csv", tmp_path)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert err == ""
        assert "(via fallback)" in out
        content = (tmp_path / "sample.md").read_text(encoding="utf-8")
        assert "| nom | description | prix |" in content

    def test_unexpected_error_all_fail_code_1_without_traceback(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def _boom(self: FallbackConverter, input_path: Path, output_path: Path) -> str:
            raise ValueError("erreur inattendue fallback")

        monkeypatch.setattr(FallbackConverter, "convert", _boom)
        source = _copy("sample.txt", tmp_path)
        code, _out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 1
        assert "erreur inattendue fallback" in err
        assert "Traceback" not in err
        assert not (tmp_path / "sample.md").exists()


class _MarkItDownSansTexte:
    """Double de MarkItDown qui réussit sans produire de texte."""

    text_content = " \n"

    def convert(self, source: str) -> object:
        return self


class TestAucunTexteProduit:
    """Une conversion sans texte n'est pas une réussite : fichier d'attente et
    code 3. Seule une source vide (0 octet) peut donner un résultat vide."""

    @pytest.mark.parametrize(
        ("nom", "contenu"),
        [("photo.png", b"\x89PNG factice"), ("page.html", b"<img src='a.png'>")],
    )
    def test_source_non_vide_code_3(
        self,
        nom: str,
        contenu: bytes,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _MarkItDownSansTexte
        )
        source = tmp_path / nom
        source.write_bytes(contenu)
        code, out, err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 3
        assert "Conversion réussie" not in out
        assert "Conversion non disponible" in err
        sortie = source.with_suffix(".md").read_text(encoding="utf-8")
        assert f"# {nom}" in sortie

    def test_pdf_sans_texte_code_3(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Avec le vrai MarkItDown : un PDF sans texte extractible (scan)."""
        pytest.importorskip("markitdown", exc_type=ImportError)
        source = ecrire_pdf(tmp_path / "scan.pdf", texte="")
        code, out, _err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 3
        assert "Conversion réussie" not in out
        assert "# scan.pdf" in (tmp_path / "scan.md").read_text(encoding="utf-8")

    def test_secours_essaye_avant_de_renoncer(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _MarkItDownSansTexte
        )
        source = _copy("sample.csv", tmp_path)
        code, out, _err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert "(via fallback)" in out

    @pytest.mark.parametrize("nom", ["vide.csv", "vide.html", "vide.txt"])
    def test_source_vide_acceptee(
        self,
        nom: str,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            markitdown_conv, "_load_markitdown", lambda: _MarkItDownSansTexte
        )
        source = tmp_path / nom
        source.touch()
        code, _out, _err = run_cli(capsys, monkeypatch, [str(source)])
        assert code == 0
        assert source.with_suffix(".md").read_text(encoding="utf-8").strip() == ""
