"""Tests d'intégration Linux (Lots 3/3b) : extension Nautilus + installateur.

Tous les tests s'exécutent dans un faux HOME (tmp_path) avec un environnement
contrôlé : rien n'est jamais écrit dans le vrai $HOME. Les scripts bash sont
exercés via subprocess, comme le ferait Nautilus ou un utilisateur.

L'extension Nautilus Python (install/nautilus-python/any2md.py) est testée
séparément dans test_extension.py (modules gi/Nautilus mockés) ; on vérifie
ici qu'elle est installée au bon emplacement par install.sh, retirée par
--uninstall, et que l'avertissement python3-nautilus absent ne fait pas
échouer l'installation.

Inclut les tests de sécurité issus de la revue : injection via noms de
fichiers (verrouillée au niveau du callback de l'extension, voir
test_extension.py), noms commençant par « - », gardes HOME, symlinks et
refus d'écraser un lanceur préexistant.
"""

from __future__ import annotations

import os
import pty
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.pdf_utils import ecrire_pdf

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INSTALL_SRC = PROJECT_ROOT / "install"
VENV_BIN = PROJECT_ROOT / ".venv" / "bin"
INSTALL_SH = INSTALL_SRC / "install.sh"
EXTENSION_SRC = INSTALL_SRC / "nautilus-python" / "any2md.py"

SYSTEM_BINS = [Path("/usr/bin"), Path("/bin")]


def _env(home: object, path_entries: list[Path], extra: dict | None = None) -> dict:
    """Environnement minimal et contrôlé : faux HOME, PATH explicite.

    ``home`` peut être un Path, une chaîne (y compris « ») ou None (variable
    HOME absente de l'environnement).
    """
    env = {
        "PATH": os.pathsep.join(str(p) for p in path_entries),
        "LANG": "C.UTF-8",
    }
    if home is not None:
        env["HOME"] = str(home)
    if extra:
        env.update(extra)
    return env


def run_installer(
    root: Path,
    home: object,
    *args: str,
    skip_pip: bool = True,
    path_prefix: tuple = (),
    extra_env: dict | None = None,
    timeout: int = 120,
    system_bins: tuple = SYSTEM_BINS,
) -> subprocess.CompletedProcess:
    """Exécute une copie de install.sh avec HOME=faux home (stdin non-TTY).

    ``system_bins`` surcharge les répertoires système du PATH (défaut :
    /usr/bin et /bin) — réservé aux tests qui doivent simuler l'absence
    d'un outil précis (ex. zenity, Lot 3c).
    """
    extra = {"ANY2MD_SKIP_PIP": "1"} if skip_pip else {}
    if extra_env:
        extra.update(extra_env)
    return subprocess.run(
        ["bash", str(root / "install" / "install.sh"), *args],
        check=False,
        env=_env(home, [*path_prefix, VENV_BIN, *system_bins], extra),
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def run_installer_tty(
    root: Path,
    home: Path,
    *args: str,
    reponse: bytes,
    timeout: int = 60,
) -> tuple[str, int]:
    """Exécute install.sh avec stdin/stdout/stderr sur un pseudo-terminal.

    La réponse est écrite d'avance dans le pty (tamponnée par la discipline
    de ligne) ; retourne (sortie complète, code retour).
    """
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        ["bash", str(root / "install" / "install.sh"), *args],
        env=_env(home, [VENV_BIN, *SYSTEM_BINS], {"ANY2MD_SKIP_PIP": "1"}),
        cwd=root,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
    )
    os.close(slave)
    try:
        os.write(master, reponse)
    except OSError:
        pass
    sortie = b""
    while True:
        try:
            chunk = os.read(master, 4096)
        except OSError:  # EIO : le processus fils a fermé le terminal
            break
        if not chunk:
            break
        sortie += chunk
    os.close(master)
    code = proc.wait(timeout=timeout)
    return sortie.decode("utf-8", "replace"), code


@pytest.fixture
def fake_project(tmp_path: Path) -> tuple[Path, Path]:
    """Copie install/ et les sources du projet dans tmp_path.

    Retourne (racine_projet, faux_HOME canonique). L'installateur attend à
    côté de install/ le package any2md/, pyproject.toml et README.md. Le HOME
    est canonicalisé (realpath) pour correspondre au HOME_CANON de l'installateur.
    """
    root = tmp_path / "projet"
    root.mkdir()
    shutil.copytree(INSTALL_SRC, root / "install")
    shutil.copytree(
        PROJECT_ROOT / "any2md",
        root / "any2md",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy2(PROJECT_ROOT / "pyproject.toml", root / "pyproject.toml")
    shutil.copy2(PROJECT_ROOT / "README.md", root / "README.md")
    home = tmp_path / "home"
    home.mkdir()
    return root, Path(os.path.realpath(home))


def _chemins(home: Path) -> tuple[Path, Path, Path]:
    """Retourne (INSTALL_DIR, BIN_DIR, EXT_DIR) pour un faux HOME."""
    return (
        home / ".local" / "share" / "any2md",
        home / ".local" / "bin",
        home / ".local" / "share" / "nautilus-python" / "extensions",
    )


# ---------------------------------------------------------------------------
# Syntaxe des scripts bash
# ---------------------------------------------------------------------------


def test_syntaxe_bash_de_install_sh() -> None:
    """bash -n ne signale aucune erreur de syntaxe sur install.sh."""
    result = subprocess.run(
        ["bash", "-n", str(INSTALL_SH)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_shellcheck_si_disponible() -> None:
    """shellcheck ne remonte aucune erreur (skip propre s'il est absent)."""
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck non disponible sur cette machine")
    result = subprocess.run(
        [shellcheck, str(INSTALL_SH)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"{INSTALL_SH.name} :\n{result.stdout}"


# ---------------------------------------------------------------------------
# Installateur (faux HOME, ANY2MD_SKIP_PIP=1)
# ---------------------------------------------------------------------------


def test_installation_skip_pip_fichiers_au_bon_endroit(
    fake_project: tuple[Path, Path],
) -> None:
    """Copies, lanceur et extension Nautilus installés aux bons emplacements."""
    root, home = fake_project
    result = run_installer(root, home)
    assert result.returncode == 0, result.stderr

    install_dir, bin_dir, ext_dir = _chemins(home)

    assert (install_dir / "any2md" / "cli.py").is_file()
    assert (install_dir / "pyproject.toml").is_file()

    lanceur = bin_dir / "any2md"
    assert lanceur.is_symlink()
    assert os.readlink(lanceur) == str(install_dir / "venv" / "bin" / "any2md")

    extension = ext_dir / "any2md.py"
    assert extension.is_file()
    assert extension.read_text(encoding="utf-8") == EXTENSION_SRC.read_text(
        encoding="utf-8"
    )

    # Message récapitulatif final, sans exécuter nautilus -q.
    assert "nautilus -q" in result.stdout


def test_installation_avertit_si_python3_nautilus_absent(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """python3-nautilus ABSENT (simulé via ANY2MD_PYTHON_CANDIDATS limité à
    un stub python3 qui échoue sur l'import gi.repository.Nautilus) :
    avertissement clair AFFICHÉ, mais l'installation ne échoue PAS (exit 0)
    et l'extension est copiée."""
    root, home = fake_project
    stub_bin = tmp_path / "stub-python-sans-nautilus"
    stub_bin.mkdir()
    stub = stub_bin / "python3"
    # -c « import sys; … » (vérification de version) réussit ; -c contenant
    # « Nautilus » (test d'import python3-nautilus) échoue.
    stub.write_text(
        "#!/bin/bash\n"
        'if [ "${1:-}" = "-c" ]; then\n'
        '    case "$2" in\n'
        "        *Nautilus*) exit 1 ;;\n"
        "        *) exit 0 ;;\n"
        "    esac\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)

    result = run_installer(root, home, extra_env={"ANY2MD_PYTHON_CANDIDATS": str(stub)})

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "python3-nautilus" in sortie
    assert "sudo apt install python3-nautilus" in sortie
    assert "nautilus -q" in sortie
    # L'extension est quand même installée : la CLI reste utilisable.
    _, _, ext_dir = _chemins(home)
    assert (ext_dir / "any2md.py").is_file()


def test_detection_python3_nautilus_teste_aussi_un_python3_hors_path(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """Faux négatif pyenv/conda : le 1er python3 candidat n'a pas gi mais un
    AUTRE candidat (ex. /usr/bin/python3 système) l'a → la détection
    (indicative) réussit, PAS d'avertissement."""
    root, home = fake_project
    sans_gi = tmp_path / "py-sans-gi" / "python3"
    sans_gi.parent.mkdir()
    sans_gi.write_text("#!/bin/bash\nexit 1\n", encoding="utf-8")
    sans_gi.chmod(0o755)
    avec_gi = tmp_path / "py-avec-gi" / "python3"
    avec_gi.parent.mkdir()
    avec_gi.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    avec_gi.chmod(0o755)

    result = run_installer(
        root,
        home,
        extra_env={"ANY2MD_PYTHON_CANDIDATS": f"{sans_gi} {avec_gi}"},
    )

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "sudo apt install python3-nautilus" not in sortie
    assert "AVERTISSEMENT" not in result.stderr


def test_installation_sans_avertissement_si_python3_nautilus_present(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """python3-nautilus PRESENT (stub python3 qui réussit tout) : pas
    d'avertissement, installation normale."""
    root, home = fake_project
    stub_bin = tmp_path / "stub-python-avec-nautilus"
    stub_bin.mkdir()
    stub = stub_bin / "python3"
    stub.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)

    result = run_installer(root, home, path_prefix=(stub_bin,))

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "sudo apt install python3-nautilus" not in sortie
    assert "AVERTISSEMENT" not in result.stderr


def test_installation_recommande_zenity_si_absent(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """Lot 3c : zenity ABSENT du PATH → mention INDICATIVE affichée dans le
    message final (fenêtre de progression recommandée), SANS échec
    (exit 0) : zenity est un recommandé, pas un prérequis."""
    root, home = fake_project
    # Répertoire d'outils système SANS zenity (liens symboliques vers les
    # vrais binaires, zenity exclu) : simule une machine sans zenity.
    sans_zenity = tmp_path / "bins-sans-zenity"
    sans_zenity.mkdir()
    for outil in (
        "bash",
        "realpath",
        "uname",
        "mkdir",
        "rm",
        "cp",
        "find",
        "ln",
        "readlink",
        "dirname",
    ):
        cible = shutil.which(outil)
        assert cible, f"outil requis introuvable pour le test : {outil}"
        (sans_zenity / outil).symlink_to(cible)

    result = run_installer(root, home, system_bins=(sans_zenity,))

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "zenity" in sortie
    assert "sudo apt install zenity" in sortie
    # L'installation reste complète malgré l'absence de zenity.
    _, _, ext_dir = _chemins(home)
    assert (ext_dir / "any2md.py").is_file()


def test_installation_sans_mention_zenity_si_present(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """Lot 3c : zenity PRÉSENT dans le PATH (stub) → PAS de mention
    « sudo apt install zenity » dans le message final."""
    root, home = fake_project
    stub_bin = tmp_path / "avec-zenity"
    stub_bin.mkdir()
    stub = stub_bin / "zenity"
    stub.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)

    result = run_installer(root, home, path_prefix=(stub_bin,))

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "sudo apt install zenity" not in sortie


def test_installation_idempotente(fake_project: tuple[Path, Path]) -> None:
    """Deux exécutions de suite : aucune erreur, résultat identique."""
    root, home = fake_project
    for _ in range(2):
        result = run_installer(root, home)
        assert result.returncode == 0, result.stderr
    _, _, ext_dir = _chemins(home)
    extension = ext_dir / "any2md.py"
    assert extension.is_file()
    assert extension.read_text(encoding="utf-8") == EXTENSION_SRC.read_text(
        encoding="utf-8"
    )


def test_reinstallation_affiche_un_avertissement(
    fake_project: tuple[Path, Path],
) -> None:
    """La réinstallation avertit du caractère destructif (remplacement)."""
    root, home = fake_project
    premier = run_installer(root, home)
    assert premier.returncode == 0, premier.stderr
    assert "Réinstallation" not in premier.stdout + premier.stderr

    second = run_installer(root, home)
    assert second.returncode == 0, second.stderr
    sortie = second.stdout + second.stderr
    assert "Réinstallation" in sortie
    assert "seront perdues" in sortie


def test_desinstallation_supprime_tout(fake_project: tuple[Path, Path]) -> None:
    """--uninstall supprime tout et avertit du caractère destructif."""
    root, home = fake_project
    assert run_installer(root, home).returncode == 0

    result = run_installer(root, home, "--uninstall")
    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "Suppression de tout le répertoire" in sortie

    install_dir, bin_dir, ext_dir = _chemins(home)
    assert not install_dir.exists() and not install_dir.is_symlink()
    lanceur = bin_dir / "any2md"
    assert not lanceur.exists() and not lanceur.is_symlink()
    assert not (ext_dir / "any2md.py").exists()


def test_desinstallation_sur_installation_inexistante(
    fake_project: tuple[Path, Path],
) -> None:
    """--uninstall sans installation préalable ne plante pas."""
    root, home = fake_project
    result = run_installer(root, home, "--uninstall")
    assert result.returncode == 0, result.stderr


# ---------------------------------------------------------------------------
# Migration de l'ancien script Lot 3 (sous-menu « Scripts »)
# ---------------------------------------------------------------------------


def _installer_ancien_script_lot3(home: Path) -> tuple[Path, Path, Path]:
    """Crée ~/.local/share/nautilus/scripts/ avec l'ancien script Lot 3 et
    un script personnel ; retourne (scripts_dir, ancien, personnel)."""
    scripts_dir = home / ".local" / "share" / "nautilus" / "scripts"
    scripts_dir.mkdir(parents=True)
    ancien = scripts_dir / "Convertir-en-MD"
    ancien.write_text("#!/bin/bash\n# ancien script Lot 3\n", encoding="utf-8")
    ancien.chmod(0o755)
    personnel = scripts_dir / "mon-script-perso"
    personnel.write_text("#!/bin/bash\n# à préserver\n", encoding="utf-8")
    return scripts_dir, ancien, personnel


def test_installation_retire_l_ancien_script_lot3(
    fake_project: tuple[Path, Path],
) -> None:
    """MAJEUR revue : chez un utilisateur ayant installé le Lot 3, l'ancien
    script « Convertir-en-MD » du sous-menu Scripts est supprimé à l'install
    3b (avertissement explicite) pour éviter le DOUBLON avec l'extension ;
    les AUTRES scripts du répertoire sont préservés."""
    root, home = fake_project
    _, ancien, personnel = _installer_ancien_script_lot3(home)

    result = run_installer(root, home)

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "Ancien script du Lot 3" in sortie
    assert not ancien.exists() and not ancien.is_symlink()
    assert personnel.read_text(encoding="utf-8") == "#!/bin/bash\n# à préserver\n"
    # Et l'extension top-level est bien installée à côté.
    _, _, ext_dir = _chemins(home)
    assert (ext_dir / "any2md.py").is_file()


def test_desinstallation_retire_aussi_l_ancien_script_lot3(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """--uninstall retire également l'ancien script Lot 3 s'il est présent
    (cas d'un utilisateur Lot 3 n'ayant jamais lancé l'install 3b). Variante
    symlink : seul le LIEN est supprimé, sa cible est préservée, ainsi que
    les scripts personnels."""
    root, home = fake_project
    scripts_dir, ancien, personnel = _installer_ancien_script_lot3(home)
    # Variante : l'ancien script est un symlink vers une cible précieuse.
    cible = tmp_path / "cible-precieuse.txt"
    cible.write_text("ne pas supprimer\n", encoding="utf-8")
    ancien.unlink()
    ancien.symlink_to(cible)

    result = run_installer(root, home, "--uninstall")

    assert result.returncode == 0, result.stderr
    sortie = result.stdout + result.stderr
    assert "Ancien script du Lot 3" in sortie
    assert not ancien.exists() and not ancien.is_symlink()
    assert cible.read_text(encoding="utf-8") == "ne pas supprimer\n"
    assert personnel.is_file()
    assert scripts_dir.is_dir(), "le répertoire scripts/ lui-même est préservé"


def test_installation_sans_ancien_script_pas_d_avertissement_migration(
    fake_project: tuple[Path, Path],
) -> None:
    """Sans ancien script Lot 3 présent : aucun avertissement de migration."""
    root, home = fake_project
    result = run_installer(root, home)
    assert result.returncode == 0, result.stderr
    assert "Ancien script du Lot 3" not in result.stdout + result.stderr


def test_desinstallation_tty_refus_ne_supprime_rien(
    fake_project: tuple[Path, Path],
) -> None:
    """Sur un TTY, répondre « n » à la confirmation abandonne sans supprimer."""
    root, home = fake_project
    assert run_installer(root, home).returncode == 0
    install_dir, _, _ = _chemins(home)

    sortie, code = run_installer_tty(root, home, "--uninstall", reponse=b"n\n")

    assert code == 0
    assert "Confirmer" in sortie
    assert "Abandon" in sortie
    assert install_dir.is_dir(), "le refus interactif doit tout préserver"


def test_desinstallation_tty_acceptee_supprime_tout(
    fake_project: tuple[Path, Path],
) -> None:
    """Sur un TTY, répondre « o » confirme la suppression."""
    root, home = fake_project
    assert run_installer(root, home).returncode == 0
    install_dir, bin_dir, ext_dir = _chemins(home)

    sortie, code = run_installer_tty(root, home, "--uninstall", reponse=b"o\n")

    assert code == 0
    assert "Confirmer" in sortie
    assert "Désinstallation terminée" in sortie
    assert not install_dir.exists()
    assert not (bin_dir / "any2md").is_symlink()
    assert not (ext_dir / "any2md.py").exists()


@pytest.mark.parametrize(
    "home_invalide", ["", "/", "/.", "///", None, "..", "relative"]
)
def test_installateur_refuse_home_invalide(
    fake_project: tuple[Path, Path], home_invalide: object
) -> None:
    """HOME vide, non défini, « / », « /. », « /// », relatif : refus exit 1."""
    root, _ = fake_project
    result = run_installer(root, home_invalide)
    assert result.returncode == 1
    assert "HOME" in result.stderr
    assert "Installation terminée" not in result.stdout


@pytest.mark.parametrize(
    "home_invalide", ["", "/", "/.", "///", None, "..", "relative"]
)
def test_desinstallateur_refuse_home_invalide(
    fake_project: tuple[Path, Path], home_invalide: object
) -> None:
    """--uninstall avec HOME invalide : refus AVANT toute suppression."""
    root, _ = fake_project
    result = run_installer(root, home_invalide, "--uninstall")
    assert result.returncode == 1
    assert "HOME" in result.stderr
    assert "Désinstallation terminée" not in result.stdout


def test_installateur_refuse_macos(fake_project: tuple[Path, Path]) -> None:
    """Sur Darwin : message « macOS sera pris en charge au Lot 5 » + exit 1."""
    root, home = fake_project
    stub = root.parent / "stub-bin"
    stub.mkdir()
    uname = stub / "uname"
    uname.write_text("#!/bin/bash\necho Darwin\n", encoding="utf-8")
    uname.chmod(0o755)

    result = run_installer(root, home, path_prefix=(stub,))

    assert result.returncode == 1
    assert "Lot 5" in result.stdout + result.stderr


def test_installateur_refuse_os_inconnu(fake_project: tuple[Path, Path]) -> None:
    """Système autre que Linux/Darwin : exit 1 propre."""
    root, home = fake_project
    stub = root.parent / "stub-bin"
    stub.mkdir()
    uname = stub / "uname"
    uname.write_text("#!/bin/bash\necho FreeBSD\n", encoding="utf-8")
    uname.chmod(0o755)

    result = run_installer(root, home, path_prefix=(stub,))

    assert result.returncode == 1


# ---------------------------------------------------------------------------
# Sécurité : lanceur, symlinks, purge du venv
# ---------------------------------------------------------------------------


def test_installation_refuse_d_ecraser_un_vrai_fichier_lanceur(
    fake_project: tuple[Path, Path],
) -> None:
    """Un VRAI fichier ~/.local/bin/any2md préexistant n'est pas écrasé."""
    root, home = fake_project
    _, bin_dir, _ = _chemins(home)
    bin_dir.mkdir(parents=True)
    lanceur = bin_dir / "any2md"
    lanceur.write_text("script personnel à préserver\n", encoding="utf-8")

    result = run_installer(root, home)

    assert result.returncode == 1
    assert "écraser" in result.stderr
    assert lanceur.read_text(encoding="utf-8") == "script personnel à préserver\n"
    assert not lanceur.is_symlink()


def test_installation_accepte_notre_symlink_lanceur(
    fake_project: tuple[Path, Path],
) -> None:
    """Un symlink pointant déjà vers notre cible est accepté (idempotence)."""
    root, home = fake_project
    install_dir, bin_dir, _ = _chemins(home)
    bin_dir.mkdir(parents=True)
    (bin_dir / "any2md").symlink_to(install_dir / "venv" / "bin" / "any2md")

    result = run_installer(root, home)

    assert result.returncode == 0, result.stderr


def test_installation_any2md_symlink_preserve_la_cible(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """INSTALL_DIR/any2md symlink vers une victime : la cible est préservée."""
    root, home = fake_project
    install_dir, _, _ = _chemins(home)
    install_dir.mkdir(parents=True)
    victime = tmp_path / "victime"
    victime.mkdir()
    (victime / "important.txt").write_text("ne pas supprimer\n", encoding="utf-8")
    (install_dir / "any2md").symlink_to(victime)

    result = run_installer(root, home)

    assert result.returncode == 0, result.stderr
    assert (victime / "important.txt").read_text(encoding="utf-8") == (
        "ne pas supprimer\n"
    )
    copie = install_dir / "any2md"
    assert copie.is_dir() and not copie.is_symlink()
    assert (copie / "cli.py").is_file()


def test_desinstallation_install_dir_symlink_preserve_la_cible(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """INSTALL_DIR symlink vers une victime : seul le lien est supprimé."""
    root, home = fake_project
    install_dir, _, _ = _chemins(home)
    install_dir.parent.mkdir(parents=True)
    victime = tmp_path / "victime"
    victime.mkdir()
    (victime / "important.txt").write_text("ne pas supprimer\n", encoding="utf-8")
    install_dir.symlink_to(victime)

    result = run_installer(root, home, "--uninstall")

    assert result.returncode == 0, result.stderr
    assert not install_dir.exists() and not install_dir.is_symlink()
    assert (victime / "important.txt").read_text(encoding="utf-8") == (
        "ne pas supprimer\n"
    )


_PYTHON3_STUB = """#!/bin/bash
# Stub de python3 pour les tests : simule la vérification de version (-c)
# et la création d'un venv (-m venv <dir>) sans installer quoi que ce soit.
if [ "${1:-}" = "-c" ]; then
    exit 0
fi
if [ "${1:-}" = "-m" ] && [ "${2:-}" = "venv" ]; then
    mkdir -p "$3/bin"
    printf '#!/bin/bash\\nexit 0\\n' > "$3/bin/pip"
    printf '#!/bin/bash\\necho "Any2MD 0.1.0"\\n' > "$3/bin/any2md"
    chmod +x "$3/bin/pip" "$3/bin/any2md"
    exit 0
fi
exit 1
"""


def _make_python3_stub(dossier: Path) -> Path:
    """Crée un stub python3 dans dossier/ et retourne le dossier."""
    dossier.mkdir()
    stub = dossier / "python3"
    stub.write_text(_PYTHON3_STUB, encoding="utf-8")
    stub.chmod(0o755)
    return dossier


def test_reinstallation_purge_le_venv(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """À la réinstallation, l'ancien venv est purgé avant recréation."""
    root, home = fake_project
    stub_bin = _make_python3_stub(tmp_path / "stub-python")
    install_dir, _, _ = _chemins(home)
    venv = install_dir / "venv"
    venv.mkdir(parents=True)
    marqueur = venv / "dependance-obsolete.txt"
    marqueur.write_text("obsolète\n", encoding="utf-8")

    result = run_installer(root, home, skip_pip=False, path_prefix=(stub_bin,))

    assert result.returncode == 0, result.stderr
    assert not marqueur.exists(), "l'ancien venv aurait dû être purgé"
    assert (venv / "bin" / "pip").is_file(), "le venv aurait dû être recréé"


def test_reinstallation_venv_symlink_preserve_la_cible(
    fake_project: tuple[Path, Path], tmp_path: Path
) -> None:
    """Un venv remplacé par un symlink ne détruit pas la cible du lien."""
    root, home = fake_project
    stub_bin = _make_python3_stub(tmp_path / "stub-python")
    install_dir, _, _ = _chemins(home)
    install_dir.mkdir(parents=True)
    victime = tmp_path / "victime-venv"
    victime.mkdir()
    (victime / "important.txt").write_text("ne pas supprimer\n", encoding="utf-8")
    (install_dir / "venv").symlink_to(victime)

    result = run_installer(root, home, skip_pip=False, path_prefix=(stub_bin,))

    assert result.returncode == 0, result.stderr
    assert (victime / "important.txt").read_text(encoding="utf-8") == (
        "ne pas supprimer\n"
    )
    venv = install_dir / "venv"
    assert venv.is_dir() and not venv.is_symlink()
    assert (venv / "bin" / "pip").is_file()


# ---------------------------------------------------------------------------
# Installation complète réelle (lent, sur demande)
# ---------------------------------------------------------------------------


@pytest.mark.slow
def test_installation_complete_reelle(fake_project: tuple[Path, Path]) -> None:
    """Chaîne complète une fois : venv + pip + lanceur + extension Nautilus."""
    root, home = fake_project
    install_dir, bin_dir, ext_dir = _chemins(home)
    # Un venv « obsolète » préexistant doit être purgé par la réinstallation.
    venv = install_dir / "venv"
    venv.mkdir(parents=True)
    marqueur = venv / "dependance-obsolete.txt"
    marqueur.write_text("obsolète\n", encoding="utf-8")

    result = run_installer(root, home, skip_pip=False, timeout=600)
    assert result.returncode == 0, result.stderr
    assert not marqueur.exists(), "l'ancien venv aurait dû être purgé"
    assert (install_dir / "venv" / "bin" / "any2md").is_file()

    # Le lanceur installé répond.
    version = subprocess.run(
        [str(bin_dir / "any2md"), "--version"],
        check=False,
        env=_env(home, [bin_dir, *SYSTEM_BINS]),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert version.returncode == 0, version.stderr
    assert "Any2MD 0.1.0" in version.stdout

    # L'extension Nautilus est installée au bon emplacement (le clic
    # graphique reste à valider manuellement sur une session doté de
    # python3-nautilus).
    extension = ext_dir / "any2md.py"
    assert extension.is_file()
    assert extension.read_text(encoding="utf-8") == EXTENSION_SRC.read_text(
        encoding="utf-8"
    )

    # Le lanceur any2md converdit directement un fichier réel (chemin avec
    # espaces), comme le fera le callback « activate » de l'extension.
    work = root.parent / "docs"
    work.mkdir()
    txt = work / "mon fichier.txt"
    txt.write_text("Conversion complète\n", encoding="utf-8")
    conversion = subprocess.run(
        [str(bin_dir / "any2md"), "--", str(txt)],
        check=False,
        env=_env(home, [bin_dir, *SYSTEM_BINS]),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert conversion.returncode == 0, conversion.stderr
    assert (work / "mon fichier.md").read_text(encoding="utf-8") == (
        "Conversion complète\n"
    )

    # Verrou packaging (fix MissingDependencyException) : dans l'installation
    # RÉELLE, les formats Office/PDF doivent passer par markitdown et non
    # basculer silencieusement sur le fallback (placeholder). Exige les extras.
    formats = root.parent / "verif-formats"
    formats.mkdir()
    docx = formats / "sample.docx"
    shutil.copyfile(PROJECT_ROOT / "tests" / "fixtures" / "sample.docx", docx)
    # Nom de base distinct du DOCX : les deux produiraient sinon le même
    # « sample.md » et le refus d'écrasement (comportement sain) ferait
    # échouer le test pour une mauvaise raison.
    pdf = ecrire_pdf(formats / "document.pdf")
    for source, attendu in (
        (docx, "Bonjour Any2MD"),
        (pdf, "Bonjour PDF Any2MD"),
    ):
        resultat = subprocess.run(
            [str(bin_dir / "any2md"), str(source)],
            check=False,
            env=_env(home, [bin_dir, *SYSTEM_BINS]),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert resultat.returncode == 0, resultat.stderr
        assert "(via markitdown)" in resultat.stdout, (
            f"{source.name} : conversion markitdown attendue dans "
            f"l'installation réelle (extras manquants ?). Sortie : "
            f"{resultat.stdout} {resultat.stderr}"
        )
        contenu = source.with_suffix(".md").read_text(encoding="utf-8")
        assert attendu in contenu, f"{source.name} : contenu inattendu : {contenu!r}"
