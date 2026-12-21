"""Tests d'intégration Linux (Lot 3) : script Nautilus + installateur.

Tous les tests s'exécutent dans un faux HOME (tmp_path) avec un environnement
contrôlé : rien n'est jamais écrit dans le vrai $HOME. Les scripts bash sont
exercés via subprocess, comme le ferait Nautilus ou un utilisateur.

Inclut les tests de sécurité issus de la revue : injection via noms de
fichiers, noms commençant par « - », gardes HOME, symlinks et refus
d'écraser un lanceur préexistant.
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
NAUTILUS_SCRIPT = INSTALL_SRC / "nautilus" / "Convertir-en-MD"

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


def run_nautilus(
    args: list,
    home: Path,
    path_entries: list[Path],
    cwd: Path | None = None,
    extra_env: dict | None = None,
    timeout: int = 120,
) -> subprocess.CompletedProcess:
    """Exécute le script Nautilus du worktree avec des arguments fichiers."""
    return subprocess.run(
        ["/bin/bash", str(NAUTILUS_SCRIPT), *[str(a) for a in args]],
        check=False,
        env=_env(home, path_entries, extra_env),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def run_installer(
    root: Path,
    home: object,
    *args: str,
    skip_pip: bool = True,
    path_prefix: tuple = (),
    timeout: int = 120,
) -> subprocess.CompletedProcess:
    """Exécute une copie de install.sh avec HOME=faux home (stdin non-TTY)."""
    extra = {"ANY2MD_SKIP_PIP": "1"} if skip_pip else None
    return subprocess.run(
        ["bash", str(root / "install" / "install.sh"), *args],
        check=False,
        env=_env(home, [*path_prefix, VENV_BIN, *SYSTEM_BINS], extra),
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
    """Retourne (INSTALL_DIR, BIN_DIR, SCRIPT_DIR) pour un faux HOME."""
    return (
        home / ".local" / "share" / "any2md",
        home / ".local" / "bin",
        home / ".local" / "share" / "nautilus" / "scripts",
    )


# ---------------------------------------------------------------------------
# Script Nautilus seul (indépendant de l'installateur)
# ---------------------------------------------------------------------------


def test_script_nautilus_convertit_les_fichiers_selectionnes(tmp_path: Path) -> None:
    """txt, csv et chemin avec espaces convertis ; répertoire et inexistant ignorés."""
    home = tmp_path / "home"
    home.mkdir()
    work = tmp_path / "docs"
    work.mkdir()

    txt = work / "note.txt"
    txt.write_text("Bonjour le monde\n", encoding="utf-8")
    csv = work / "donnees.csv"
    csv.write_text("nom,age\nalice,30\n", encoding="utf-8")
    espace = work / "mon fichier avec espaces.txt"
    espace.write_text("Contenu espacé\n", encoding="utf-8")
    dossier = work / "dossier"
    dossier.mkdir()
    inexistant = work / "inexistant.txt"

    result = run_nautilus(
        [txt, csv, espace, dossier, inexistant],
        home,
        [VENV_BIN, *SYSTEM_BINS],
    )

    assert result.returncode == 0, result.stderr
    # TXT : conversion fallback = copie verbatim du contenu.
    assert (work / "note.md").read_text(encoding="utf-8") == "Bonjour le monde\n"
    # CSV : table Markdown (MarkItDown ou fallback), les données sont préservées.
    csv_md = (work / "donnees.md").read_text(encoding="utf-8")
    assert "nom" in csv_md
    assert "alice" in csv_md
    # Chemin avec espaces : quoting soigné, .md créé à côté.
    assert (work / "mon fichier avec espaces.md").read_text(
        encoding="utf-8"
    ) == "Contenu espacé\n"
    # Répertoire et fichier inexistant ignorés : aucun .md parasite.
    assert not (work / "dossier.md").exists()
    assert not (work / "inexistant.md").exists()


def test_script_nautilus_code_1_si_une_conversion_echoue(tmp_path: Path) -> None:
    """Code retour 1 si au moins une conversion demandée échoue."""
    home = tmp_path / "home"
    home.mkdir()
    work = tmp_path / "docs"
    work.mkdir()
    txt = work / "note.txt"
    txt.write_text("Bonjour\n", encoding="utf-8")
    # any2md refuse d'écraser une sortie existante sans -f : échec garanti.
    (work / "note.md").write_text("déjà là\n", encoding="utf-8")

    result = run_nautilus([txt], home, [VENV_BIN, *SYSTEM_BINS])

    assert result.returncode == 1


def test_script_nautilus_any2md_absent_du_path(tmp_path: Path) -> None:
    """any2md absent du PATH : message d'erreur clair sur stderr + exit 1."""
    home = tmp_path / "home"
    home.mkdir()
    stub = tmp_path / "bin-vide"
    stub.mkdir()  # PATH ne contient aucun any2md ni zenity
    txt = tmp_path / "note.txt"
    txt.write_text("Bonjour\n", encoding="utf-8")

    result = run_nautilus([txt], home, [stub])

    assert result.returncode == 1
    assert "any2md" in result.stderr
    assert not (tmp_path / "note.md").exists()


def test_script_nautilus_notifie_via_zenity_si_disponible(tmp_path: Path) -> None:
    """any2md absent mais zenity disponible : notification zenity émise."""
    home = tmp_path / "home"
    home.mkdir()
    stub = tmp_path / "bin"
    stub.mkdir()
    marker = tmp_path / "zenity-appele"
    zenity = stub / "zenity"
    # Chemin absolu pour touch : le PATH du test ne contient que le stub.
    zenity.write_text(
        "#!/bin/bash\n/usr/bin/touch " + str(marker) + "\n", encoding="utf-8"
    )
    zenity.chmod(0o755)
    txt = tmp_path / "note.txt"
    txt.write_text("Bonjour\n", encoding="utf-8")

    result = run_nautilus([txt], home, [stub])

    assert result.returncode == 1
    assert marker.exists(), "zenity aurait dû être appelé pour notifier l'erreur"


def test_script_nautilus_fichiers_commencant_par_tiret(tmp_path: Path) -> None:
    """Fichiers « -f », « --help », « --version » : conversion RÉELLE exigée.

    Sans le séparateur « -- », argparse parsait ces noms comme des options :
    --help/--version sortaient en 0 SANS convertir (faux succès silencieux).
    Testé en chemin relatif (nu) et absolu.
    """
    home = tmp_path / "home"
    home.mkdir()
    noms = ["-f", "--help", "--version"]

    for mode in ("relatif", "absolu"):
        work = tmp_path / mode
        work.mkdir()
        for nom in noms:
            (work / nom).write_text(f"contenu de {nom}\n", encoding="utf-8")

        if mode == "relatif":
            args = noms  # noms nus, résolus par rapport au cwd
            cwd = work
        else:
            args = [str(work / nom) for nom in noms]
            cwd = tmp_path

        result = run_nautilus(args, home, [VENV_BIN, *SYSTEM_BINS], cwd=cwd)

        assert result.returncode == 0, f"{mode} : {result.stderr}"
        # Pas d'aide argparse : la conversion a bien eu lieu.
        assert "usage:" not in result.stdout.lower(), f"{mode} : {result.stdout}"
        for nom in noms:
            md = work / f"{nom}.md"
            assert md.is_file(), f"{mode} : {nom}.md non créé (faux succès ?)"
            assert md.stat().st_size > 0


def test_script_nautilus_injection_noms_de_fichiers(tmp_path: Path) -> None:
    """Noms piégés : aucune exécution, argv transmis intact à any2md.

    any2md est remplacée par un stub qui journalise ses arguments (séparés
    par NUL) ; on vérifie qu'aucun fichier PWNED n'est créé et que chaque
    nom — y compris « $(touch PWNED) », backticks, « ; », newline, guillemets —
    arrive tel quel dans l'argv, précédé du séparateur « -- ».
    """
    home = tmp_path / "home"
    home.mkdir()
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()
    log = tmp_path / "argv.log"
    stub = stub_bin / "any2md"
    stub.write_text(
        '#!/bin/bash\nprintf \'%s\\0\' "$@" >> "$ANY2MD_ARGV_LOG"\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)

    work = tmp_path / "work"
    work.mkdir()
    noms = [
        "$(touch PWNED)",
        "`touch PWNED`",
        "; touch PWNED;",
        "guillemets \" doubles et ' simples",
        "ligne1\nligne2.txt",
        "accentué-éàü.txt",
    ]
    for nom in noms:
        (work / nom).write_text("x\n", encoding="utf-8")

    result = run_nautilus(
        noms,
        home,
        [stub_bin],
        cwd=work,
        extra_env={"ANY2MD_ARGV_LOG": str(log)},
    )

    assert result.returncode == 0, result.stderr
    # argv intact : « -- » puis le nom exact, pour chaque fichier, dans l'ordre.
    attendu = b"".join(b"--\0" + os.fsencode(nom) + b"\0" for nom in noms)
    assert log.read_bytes() == attendu
    # Aucune injection : aucun fichier PWNED nulle part, aucun fichier créé.
    assert not (work / "PWNED").exists()
    assert not (tmp_path / "PWNED").exists()
    assert not (home / "PWNED").exists()
    assert sorted(p.name for p in work.iterdir()) == sorted(noms)


# ---------------------------------------------------------------------------
# Syntaxe des scripts bash
# ---------------------------------------------------------------------------


def test_syntaxe_bash_des_deux_scripts() -> None:
    """bash -n ne signale aucune erreur de syntaxe sur les deux scripts."""
    for script in (INSTALL_SH, NAUTILUS_SCRIPT):
        result = subprocess.run(
            ["bash", "-n", str(script)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"{script.name} : {result.stderr}"


def test_shellcheck_si_disponible() -> None:
    """shellcheck ne remonte aucune erreur (skip propre s'il est absent)."""
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck non disponible sur cette machine")
    for script in (INSTALL_SH, NAUTILUS_SCRIPT):
        result = subprocess.run(
            [shellcheck, str(script)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"{script.name} :\n{result.stdout}"


# ---------------------------------------------------------------------------
# Installateur (faux HOME, ANY2MD_SKIP_PIP=1)
# ---------------------------------------------------------------------------


def test_installation_skip_pip_fichiers_au_bon_endroit(
    fake_project: tuple[Path, Path],
) -> None:
    """Copies, lanceur et script Nautilus installés aux bons emplacements."""
    root, home = fake_project
    result = run_installer(root, home)
    assert result.returncode == 0, result.stderr

    install_dir, bin_dir, script_dir = _chemins(home)

    assert (install_dir / "any2md" / "cli.py").is_file()
    assert (install_dir / "pyproject.toml").is_file()

    lanceur = bin_dir / "any2md"
    assert lanceur.is_symlink()
    assert os.readlink(lanceur) == str(install_dir / "venv" / "bin" / "any2md")

    nautilus = script_dir / "Convertir-en-MD"
    assert nautilus.is_file()
    assert os.access(nautilus, os.X_OK)
    assert nautilus.read_text(encoding="utf-8") == NAUTILUS_SCRIPT.read_text(
        encoding="utf-8"
    )

    # Message récapitulatif final, sans exécuter nautilus -q.
    assert "nautilus -q" in result.stdout


def test_installation_idempotente(fake_project: tuple[Path, Path]) -> None:
    """Deux exécutions de suite : aucune erreur, résultat identique."""
    root, home = fake_project
    for _ in range(2):
        result = run_installer(root, home)
        assert result.returncode == 0, result.stderr
    _, _, script_dir = _chemins(home)
    nautilus = script_dir / "Convertir-en-MD"
    assert nautilus.is_file()
    assert os.access(nautilus, os.X_OK)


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

    install_dir, bin_dir, script_dir = _chemins(home)
    assert not install_dir.exists() and not install_dir.is_symlink()
    lanceur = bin_dir / "any2md"
    assert not lanceur.exists() and not lanceur.is_symlink()
    assert not (script_dir / "Convertir-en-MD").exists()


def test_desinstallation_sur_installation_inexistante(
    fake_project: tuple[Path, Path],
) -> None:
    """--uninstall sans installation préalable ne plante pas."""
    root, home = fake_project
    result = run_installer(root, home, "--uninstall")
    assert result.returncode == 0, result.stderr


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
    install_dir, bin_dir, script_dir = _chemins(home)

    sortie, code = run_installer_tty(root, home, "--uninstall", reponse=b"o\n")

    assert code == 0
    assert "Confirmer" in sortie
    assert "Désinstallation terminée" in sortie
    assert not install_dir.exists()
    assert not (bin_dir / "any2md").is_symlink()
    assert not (script_dir / "Convertir-en-MD").exists()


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
    """Chaîne complète une fois : venv + pip + lanceur + script Nautilus installé."""
    root, home = fake_project
    install_dir, bin_dir, _ = _chemins(home)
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

    # Le script Nautilus installé convertit un fichier réel (chemin avec espaces).
    work = root.parent / "docs"
    work.mkdir()
    txt = work / "mon fichier.txt"
    txt.write_text("Conversion complète\n", encoding="utf-8")
    nautilus = home / ".local" / "share" / "nautilus" / "scripts" / "Convertir-en-MD"
    conversion = subprocess.run(
        ["/bin/bash", str(nautilus), str(txt)],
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
