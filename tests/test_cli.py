"""Tests du point d'entrée CLI (any2md/cli.py).

Écrits en TDD depuis les critères d'acceptation 1.1 à 1.4 du Lot 1.
"""

import sys
from pathlib import Path

import pytest

from any2md.cli import EXIT_UNAVAILABLE, main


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
    """Critères 1.2 et 1.3 : détection sur fichier existant.

    Un .docx vide n'est convertible ni par markitdown ni par le fallback :
    la chaîne aboutit à un placeholder -> code 3 (EXIT_UNAVAILABLE), plus
    de faux « Conversion réussie ».
    """

    def test_exit_unavailable_is_3(self) -> None:
        """Contrat : le code « conversion non disponible » vaut 3."""
        assert EXIT_UNAVAILABLE == 3

    def test_docx_detected(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.docx"
        f.touch()
        code, out, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == EXIT_UNAVAILABLE
        assert "Format détecté : docx" in out
        assert "Conversion réussie" not in out
        assert "Conversion non disponible pour ce format (docx)" in err

    def test_unknown_extension_detected(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        f = tmp_path / "fichier.xyz"
        f.touch()
        code, out, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == EXIT_UNAVAILABLE
        assert "Format détecté : unknown" in out
        assert "Conversion non disponible pour ce format (unknown)" in err

    def test_conversion_succeeds_message(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Lot 2 : la conversion est implémentée -> message de succès + fichier créé.

        Remplace l'ancien test_not_implemented_message (obsolète depuis le Lot 2).
        """
        f = tmp_path / "fichier.txt"
        f.write_text("Bonjour Any2MD", encoding="utf-8")
        code, out, _ = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert "Conversion non encore implémentée" not in out
        assert "Conversion réussie" in out
        assert (tmp_path / "fichier.md").read_text(encoding="utf-8") == "Bonjour Any2MD"

    def test_output_and_force_options_accepted(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # .docx vide -> placeholder (code 3) : prouve que -o/-f sont bien
        # parsés (pas un code 2 argparse) et que la sortie demandée est utilisée.
        f = tmp_path / "fichier.docx"
        f.touch()
        target = tmp_path / "out.md"
        code, out, err = run_cli(capsys, monkeypatch, [str(f), "-o", str(target), "-f"])
        assert code == EXIT_UNAVAILABLE
        assert "Format détecté : docx" in out
        assert f"Fichier placeholder créé : {target}" in err
        assert target.exists()

    def test_output_option_writes_to_requested_path(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Lot 2 : -o est fonctionnel (plus d'avertissement « options ignorées »).

        Remplace l'ancien test_ignored_options_warn_on_stderr (obsolète).
        """
        f = tmp_path / "fichier.txt"
        f.write_text("Bonjour", encoding="utf-8")
        target = tmp_path / "out.md"
        code, out, err = run_cli(capsys, monkeypatch, [str(f), "-o", str(target)])
        assert code == 0
        assert "ignorées" not in err
        assert f"Conversion réussie : {target}" in out
        assert target.read_text(encoding="utf-8") == "Bonjour"

    def test_force_option_overwrites_existing_output(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Lot 2 : -f est fonctionnel et écrase la sortie existante.

        Remplace l'ancien test_ignored_options_warn_with_force_only (obsolète).
        """
        f = tmp_path / "fichier.txt"
        f.write_text("nouveau contenu", encoding="utf-8")
        output = tmp_path / "fichier.md"
        output.write_text("ancien contenu", encoding="utf-8")
        code, _, err = run_cli(capsys, monkeypatch, [str(f), "-f"])
        assert code == 0
        assert "ignorées" not in err
        assert output.read_text(encoding="utf-8") == "nouveau contenu"

    def test_no_warning_without_options(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Sans -o/-f, aucun avertissement ne doit être émis (conversion .txt)."""
        f = tmp_path / "fichier.txt"
        f.write_text("Bonjour", encoding="utf-8")
        code, _, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == 0
        assert err == ""

    def test_path_with_spaces_and_uppercase_extension(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Chemin avec espaces + extension majuscule -> détection correcte.

        .DOCX vide -> placeholder : code 3, pas de faux succès.
        """
        f = tmp_path / "mon fichier important.DOCX"
        f.touch()
        code, out, err = run_cli(capsys, monkeypatch, [str(f)])
        assert code == EXIT_UNAVAILABLE
        assert "Format détecté : docx" in out
        assert "Conversion non disponible pour ce format (docx)" in err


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
