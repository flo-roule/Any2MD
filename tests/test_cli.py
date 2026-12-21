"""Tests du point d'entrée CLI (any2md/cli.py).

Écrits en TDD depuis les critères d'acceptation 1.1 à 1.4 du Lot 1.
"""

import sys
from pathlib import Path

import pytest

from any2md.cli import main


def run_cli(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> tuple[int, str, str]:
    """Exécute main() avec les arguments donnés et capture les sorties."""
    monkeypatch.setattr(sys, "argv", ["any2md", *argv])
    code = main()
    captured = capsys.readouterr()
    return code, captured.out, captured.err


class TestHelp:
    """Critère 1.1 : python -m any2md --help affiche l'aide, code 0."""

    def test_help_exits_zero(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["any2md", "--help"])
        with pytest.raises(SystemExit) as excinfo:
            main()
        assert excinfo.value.code == 0
        out = capsys.readouterr().out
        assert "usage" in out.lower()

    def test_help_mentions_positional_file(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["any2md", "--help"])
        with pytest.raises(SystemExit):
            main()
        out = capsys.readouterr().out
        assert "file" in out
        assert "--output" in out
        assert "--force" in out
        assert "--version" in out


class TestVersion:
    """--version affiche 'Any2MD 0.1.0'."""

    def test_version(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["any2md", "--version"])
        with pytest.raises(SystemExit) as excinfo:
            main()
        assert excinfo.value.code == 0
        out = capsys.readouterr().out
        assert "Any2MD 0.1.0" in out


class TestDetectedFormat:
    """Critères 1.2 et 1.3 : détection sur fichier existant, code 0."""

    def test_docx_detected(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.docx"
        f.touch()
        code, out, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert "Format détecté : docx" in out
        assert err == ""

    def test_unknown_extension_detected(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.xyz"
        f.touch()
        code, out, _ = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert "Format détecté : unknown" in out

    def test_not_implemented_message(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.docx"
        f.touch()
        code, out, _ = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert "Conversion non encore implémentée (Lot 2)." in out

    def test_output_and_force_options_accepted(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.docx"
        f.touch()
        code, out, _ = run_cli(
            capsys, monkeypatch, [str(f), "-o", str(tmp_path / "out.md"), "-f"]
        )
        assert code == 0
        assert "Format détecté : docx" in out

    def test_ignored_options_warn_on_stderr(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """-o/-f fournis -> avertissement sur stderr (options ignorées au Lot 1)."""
        f = tmp_path / "fichier.docx"
        f.touch()
        code, _, err = run_cli(
            capsys, monkeypatch, [str(f), "-o", str(tmp_path / "out.md")]
        )
        assert code == 0
        assert "Note : options -o/-f ignorées (conversion implémentée au Lot 2)." in err

    def test_ignored_options_warn_with_force_only(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.docx"
        f.touch()
        code, _, err = run_cli(capsys, monkeypatch, [str(f), "-f"])
        assert code == 0
        assert "Note : options -o/-f ignorées (conversion implémentée au Lot 2)." in err

    def test_no_warning_without_options(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Sans -o/-f, aucun avertissement ne doit être émis."""
        f = tmp_path / "fichier.docx"
        f.touch()
        code, _, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert err == ""

    def test_path_with_spaces_and_uppercase_extension(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Chemin avec espaces + extension majuscule -> détection correcte."""
        f = tmp_path / "mon fichier important.DOCX"
        f.touch()
        code, out, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert "Format détecté : docx" in out
        assert err == ""


class TestInvalidArguments:
    """Argument invalide -> code 2 (comportement standard argparse)."""

    def test_missing_positional_argument(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["any2md"])
        with pytest.raises(SystemExit) as excinfo:
            main()
        assert excinfo.value.code == 2

    def test_unknown_option(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["any2md", "--bogus", "fichier.docx"])
        with pytest.raises(SystemExit) as excinfo:
            main()
        assert excinfo.value.code == 2


class TestMissingFile:
    """Critère 1.4 : fichier inexistant -> code 5 + message sur stderr."""

    def test_missing_file_returns_5(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        missing = tmp_path / "inexistant.txt"
        code, out, err = run_cli(capsys, monkeypatch, [str(missing)])
        assert code == 5
        assert out == ""
        assert f"Erreur : fichier introuvable : {missing}" in err

    def test_missing_file_no_detection_attempted(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        missing = tmp_path / "inexistant.docx"
        code, out, _ = run_cli(capsys, monkeypatch, [str(missing)])
        assert code == 5
        assert "Format détecté" not in out

    def test_directory_input_returns_5(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Un répertoire passé en entrée est refusé : code 5 + message stderr."""
        code, out, err = run_cli(capsys, monkeypatch, [str(tmp_path)])
        assert code == 5
        assert out == ""
        assert f"Erreur : fichier introuvable : {tmp_path}" in err

    def test_broken_symlink_returns_5(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Un lien symbolique cassé est refusé : code 5 + message stderr."""
        link = tmp_path / "lien_casse.docx"
        link.symlink_to(tmp_path / "cible_inexistante.docx")
        code, out, err = run_cli(capsys, monkeypatch, [str(link)])
        assert code == 5
        assert out == ""
        assert f"Erreur : fichier introuvable : {link}" in err
