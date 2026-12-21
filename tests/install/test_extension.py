"""Tests de l'extension Nautilus Python « Convertir en MD » (Lot 3b).

L'extension (install/nautilus-python/any2md.py) n'est PAS chargeable ici :
python3-nautilus n'est pas installable dans cet environnement. Elle est donc
chargée avec les modules ``gi``, ``gi.repository``, ``gi.repository.Nautilus``
et ``gi.repository.GObject`` MOCKÉS dans ``sys.modules`` (classes factices
ci-dessous), puis exercée comme le ferait Nautilus.

Couvre : libellé exact de l'item, filtrage de la sélection (fichier régulier
local, multi-sélection, répertoires, emplacements non locaux, FileInfo
défaillant), compatibilité anciennes/nouvelles API de ``get_file_items``,
``gi.require_version`` (4.1 + repli 4.0), ``get_background_items`` (clic dans
le vide), et surtout la SÉCURITÉ et la ROBUSTESSE du callback « activate » :

- le handler RETOURNE IMMÉDIATEMENT (travail déporté dans un thread daemon,
  conversions séquentielles DANS le thread, zenity appelé depuis le thread) ;
- un any2md qui pend est borné par un timeout explicite (constante
  surchargeable en test) : processus tué, échec signalé ;
- argv transmis intacts à ``any2md`` (liste d'arguments, jamais de shell),
  noms piégeux sans injection ;
- sortie non-UTF-8 d'any2md (UnicodeDecodeError) : le lot n'avorte pas ;
- échecs gérés sans exception non maîtrisée, notification zenity
  récapitulative uniquement si zenity existe.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXTENSION = PROJECT_ROOT / "install" / "nautilus-python" / "any2md.py"


# ---------------------------------------------------------------------------
# Classes factices gi / Nautilus
# ---------------------------------------------------------------------------


class FakeGObject:
    """GObject.GObject factice : classe de base simple."""

    def __init__(self, *args, **kwargs):
        super().__init__()


class FakeMenuProvider:
    """Nautilus.MenuProvider factice (interface marqueur)."""


class FakeMenuItem:
    """Nautilus.MenuItem factice : enregistre name/label/tip/icon + callbacks."""

    def __init__(self, name=None, label=None, tip=None, icon=None):
        self.name = name
        self.label = label
        self.tip = tip
        self.icon = icon
        self.callbacks = {}

    def connect(self, signal, callback, *user_data):
        self.callbacks[signal] = (callback, user_data)
        return 1

    def activate(self, *args):
        """Déclenche le callback « activate » comme le ferait Nautilus.

        Retourne le résultat du callback (le handler de l'extension
        retourne le thread de conversion, que les tests joignent).
        """
        callback, user_data = self.callbacks["activate"]
        return callback(self, *args, *user_data)


class FakeLocation:
    """GFile factice retourné par FileInfo.get_location()."""

    def __init__(self, path, scheme="file"):
        self._path = path
        self._scheme = scheme

    def get_path(self):
        return self._path

    def get_uri_scheme(self):
        return self._scheme

    def get_uri(self):
        return f"{self._scheme}://{self._path}"


class FakeFileInfo:
    """Nautilus.FileInfo factice (get_location/get_uri/get_uri_scheme/is_directory)."""

    def __init__(
        self,
        path,
        directory=False,
        scheme="file",
        with_location=True,
        uri=None,
    ):
        self._path = path
        self._directory = directory
        self._scheme = scheme
        self._with_location = with_location
        if uri is not None:
            self._uri = uri
        elif path is not None:
            self._uri = f"{scheme}://{path}"
        else:
            self._uri = f"{scheme}:///"

    def is_directory(self):
        return self._directory

    def get_location(self):
        if not self._with_location:
            return None
        return FakeLocation(self._path, self._scheme)

    def get_uri(self):
        return self._uri

    def get_uri_scheme(self):
        return self._scheme

    def get_name(self):
        return os.path.basename(self._path) if self._path else ""


class FakeFileInfoDefaillant(FakeFileInfo):
    """FileInfo dont TOUTES les méthodes lèvent une exception."""

    def is_directory(self):
        raise RuntimeError("boom is_directory")

    def get_location(self):
        raise RuntimeError("boom get_location")

    def get_uri(self):
        raise RuntimeError("boom get_uri")

    def get_uri_scheme(self):
        raise RuntimeError("boom get_uri_scheme")


# ---------------------------------------------------------------------------
# Chargement de l'extension avec gi mocké
# ---------------------------------------------------------------------------


def _installer_mocks_gi(monkeypatch: pytest.MonkeyPatch, require_version=None) -> None:
    """Remplace les modules gi/Nautilus/GObject par des factices.

    ``gi.require_version`` est aussi mocké : par défaut une fonction factice
    qui accepte tout en enregistrant ses appels dans
    ``gi.appels_require_version`` (liste de tuples (namespace, version)) ;
    ``require_version`` permet de fournir une implémentation dédiée (ex. :
    simuler l'absence de la version 4.1 pour tester le repli 4.0).
    """
    gi = types.ModuleType("gi")
    repository = types.ModuleType("gi.repository")
    nautilus = types.ModuleType("gi.repository.Nautilus")
    gobject = types.ModuleType("gi.repository.GObject")

    gobject.GObject = FakeGObject
    nautilus.MenuProvider = FakeMenuProvider
    nautilus.MenuItem = FakeMenuItem
    repository.Nautilus = nautilus
    repository.GObject = gobject
    gi.repository = repository

    appels = []

    def require_version_defaut(namespace, version):
        appels.append((namespace, version))

    gi.require_version = require_version or require_version_defaut
    gi.appels_require_version = appels

    for nom, module in (
        ("gi", gi),
        ("gi.repository", repository),
        ("gi.repository.Nautilus", nautilus),
        ("gi.repository.GObject", gobject),
    ):
        monkeypatch.setitem(sys.modules, nom, module)


def _charger_extension():
    """Charge install/nautilus-python/any2md.py (gi déjà mocké)."""
    spec = importlib.util.spec_from_file_location(
        "any2md_extension_nautilus", EXTENSION
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def extension(monkeypatch: pytest.MonkeyPatch):
    """Charge install/nautilus-python/any2md.py avec gi/Nautilus mockés."""
    _installer_mocks_gi(monkeypatch)
    return _charger_extension()


def _items(extension, *args) -> list:
    """Instancie le provider et appelle get_file_items(*args)."""
    provider = extension.Any2MDMenuProvider()
    return provider.get_file_items(*args)


def _activer_et_attendre(item, timeout: float = 10.0):
    """Déclenche « activate » puis attend la fin du thread de conversion.

    Le handler RETOURNE IMMÉDIATEMENT (travail déporté dans un thread) en
    retournant le thread : le test le joint avec un timeout pour ne jamais
    pendre la suite.
    """
    thread = item.activate()
    assert thread is not None, "le handler doit retourner le thread de conversion"
    thread.join(timeout=timeout)
    assert not thread.is_alive(), "le thread de conversion n'a pas terminé à temps"
    return thread


def _fake_subprocess(monkeypatch, extension, run_impl) -> list:
    """Remplace extension.subprocess par un factice ; retourne la liste des appels.

    ``run_impl(args, kwargs)`` doit retourner un subprocess.CompletedProcess
    (ou lever une exception). Seuls ``run``, ``SubprocessError`` et
    ``TimeoutExpired`` sont exposés, comme le fait le module subprocess réel
    pour l'extension.
    """
    appels = []

    def fake_run(args, **kwargs):
        appels.append((list(args), dict(kwargs)))
        return run_impl(args, kwargs)

    factice = types.SimpleNamespace(
        run=fake_run,
        SubprocessError=subprocess.SubprocessError,
        TimeoutExpired=subprocess.TimeoutExpired,
    )
    monkeypatch.setattr(extension, "subprocess", factice)
    return appels


def _sans_zenity(monkeypatch, extension) -> None:
    """Simule l'absence de zenity sur la machine."""
    monkeypatch.setattr(
        extension, "shutil", types.SimpleNamespace(which=lambda nom: None)
    )


def _avec_zenity(monkeypatch, extension) -> None:
    """Simule la présence de zenity sur la machine."""
    monkeypatch.setattr(
        extension,
        "shutil",
        types.SimpleNamespace(
            which=lambda nom: "/usr/bin/zenity" if nom == "zenity" else None
        ),
    )


def _ok(args, kwargs):
    return subprocess.CompletedProcess(args, 0, "", "")


def _installer_stub_bin(tmp_path: Path, monkeypatch, scripts: dict) -> Path:
    """Crée un répertoire de stubs exécutables et le met en tête de PATH."""
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()
    for nom, contenu in scripts.items():
        stub = stub_bin / nom
        stub.write_text(contenu, encoding="utf-8")
        stub.chmod(0o755)
    monkeypatch.setenv("PATH", str(stub_bin) + os.pathsep + os.environ.get("PATH", ""))
    return stub_bin


# ---------------------------------------------------------------------------
# gi.require_version (arbitrage agent principal : évite le PyGIWarning)
# ---------------------------------------------------------------------------


def test_require_version_appele_avec_nautilus(extension) -> None:
    """gi.require_version est appelé avec « Nautilus » (4.1) AVANT
    l'import from gi.repository — sans lui, le vrai gi émet un PyGIWarning."""
    assert ("Nautilus", "4.1") in extension.gi.appels_require_version


def test_require_version_repli_4_0_si_4_1_absent(monkeypatch) -> None:
    """Si la version 4.1 est indisponible (ValueError, constaté avec le vrai
    gi), repli sur 4.0 : les deux appels sont journalisés, dans l'ordre, et
    le module reste chargeable et utilisable."""
    appels = []

    def require_version(namespace, version):
        appels.append((namespace, version))
        if version == "4.1":
            raise ValueError("Namespace Nautilus not available for version 4.1")

    _installer_mocks_gi(monkeypatch, require_version)
    module = _charger_extension()

    assert appels == [("Nautilus", "4.1"), ("Nautilus", "4.0")]
    assert module.Any2MDMenuProvider().get_file_items([]) == []


def test_require_version_echec_total_propage(monkeypatch) -> None:
    """Si NI 4.1 NI 4.0 ne sont disponibles, l'erreur de chargement
    remonte (ValueError) : Nautilus journalise une extension en échec
    plutôt qu'un comportement indéfini."""

    def require_version(namespace, version):
        raise ValueError(f"Namespace {namespace} not available for version {version}")

    _installer_mocks_gi(monkeypatch, require_version)
    with pytest.raises(ValueError):
        _charger_extension()


# ---------------------------------------------------------------------------
# Item de menu : libellé, filtrage de la sélection
# ---------------------------------------------------------------------------


def test_item_present_pour_un_fichier_regulier_local(extension, tmp_path) -> None:
    """Un fichier régulier local seul : item présent, libellé exact."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")

    items = _items(extension, [FakeFileInfo(str(fichier))])

    assert len(items) == 1
    item = items[0]
    assert item.name == "Any2MD::convertir_en_md"
    assert item.label == "Convertir en MD"
    assert item.tip == "Convertit le(s) fichier(s) sélectionné(s) en Markdown (.md)"
    assert item.icon, "une icône sobre existante doit être renseignée"
    assert "activate" in item.callbacks


def test_compatibility_ancienne_api_avec_window(extension, tmp_path) -> None:
    """Ancienne API : get_file_items(window, files) — le DERNIER argument
    est la liste des fichiers ; l'item doit être présent dans les deux API."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    info = FakeFileInfo(str(fichier))

    nouvelle_api = _items(extension, [info])  # get_file_items(files)
    ancienne_api = _items(extension, object(), [info])  # get_file_items(window, files)

    assert len(nouvelle_api) == 1
    assert len(ancienne_api) == 1
    assert ancienne_api[0].label == "Convertir en MD"


def test_multi_selection_fichiers_reguliers(extension, tmp_path) -> None:
    """Multi-sélection de fichiers réguliers : UN SEUL item pour la sélection."""
    infos = []
    for nom in ("a.txt", "b.txt", "c.txt"):
        chemin = tmp_path / nom
        chemin.write_text(f"contenu {nom}\n", encoding="utf-8")
        infos.append(FakeFileInfo(str(chemin)))

    items = _items(extension, infos)

    assert len(items) == 1
    assert items[0].label == "Convertir en MD"


def test_item_absent_pour_repertoire_seul(extension, tmp_path) -> None:
    """Répertoire seul : pas d'item."""
    dossier = tmp_path / "dossier"
    dossier.mkdir()

    assert _items(extension, [FakeFileInfo(str(dossier), directory=True)]) == []


def test_item_absent_pour_selection_vide(extension) -> None:
    """Sélection vide (liste vide, None ou aucun argument) : pas d'item."""
    assert _items(extension, []) == []
    assert _items(extension, None) == []
    assert _items(extension) == []


def test_item_absent_pour_fichiers_non_locaux(extension, tmp_path) -> None:
    """Emplacements non locaux (trash://, ftp://) : pas d'item."""
    corbeille = FakeFileInfo(None, scheme="trash", uri="trash:///note.txt")
    ftp = FakeFileInfo("/distant/note.txt", scheme="ftp")
    smb = FakeFileInfo("/partage/note.txt", scheme="smb")

    assert _items(extension, [corbeille]) == []
    assert _items(extension, [ftp]) == []
    assert _items(extension, [smb]) == []
    assert _items(extension, [corbeille, ftp, smb]) == []


def test_item_present_si_au_moins_un_fichier_local(extension, tmp_path) -> None:
    """Sélection mixte (local + trash + répertoire) : item présent."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    dossier = tmp_path / "dossier"
    dossier.mkdir()

    items = _items(
        extension,
        [
            FakeFileInfo(None, scheme="trash", uri="trash:///autre.txt"),
            FakeFileInfo(str(dossier), directory=True),
            FakeFileInfo(str(fichier)),
        ],
    )

    assert len(items) == 1


def test_repli_sans_location_via_uri(extension, tmp_path) -> None:
    """get_location() absent : repli sur get_uri() (file://…) pour le chemin."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    info = FakeFileInfo(str(fichier), with_location=False, uri=f"file://{fichier}")

    items = _items(extension, [info])

    assert len(items) == 1


def test_fileinfo_defaillant_filtre_sans_crash(extension) -> None:
    """Revue : un FileInfo dont les méthodes LÈVENT une exception ne doit pas
    faire planter get_file_items — il est filtré proprement (item absent)."""
    assert _items(extension, [FakeFileInfoDefaillant("/x")]) == []


def test_fileinfo_defaillant_ne_casse_pas_la_selection_mixte(
    extension, tmp_path, monkeypatch
) -> None:
    """Sélection mixte (FileInfo défaillant + fichier sain) : item présent,
    et le callback ne convertit QUE le fichier sain."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    appels = _fake_subprocess(monkeypatch, extension, _ok)
    _sans_zenity(monkeypatch, extension)

    items = _items(
        extension, [FakeFileInfoDefaillant("/x"), FakeFileInfo(str(fichier))]
    )

    assert len(items) == 1
    _activer_et_attendre(items[0])
    assert [args for args, _ in appels] == [["any2md", "--", str(fichier)]]


def test_get_background_items_retourne_liste_vide(extension, tmp_path) -> None:
    """Clic droit dans le vide (dossier courant) : AUCUN item. Implémenté
    explicitement car le stub d'interface Nautilus lève TypeError s'il est
    invoqué sans surcharge (journalisé par nautilus-python)."""
    provider = extension.Any2MDMenuProvider()
    dossier = tmp_path / "dossier"
    dossier.mkdir()
    assert (
        provider.get_background_items(FakeFileInfo(str(dossier), directory=True)) == []
    )
    assert provider.get_background_items() == []


# ---------------------------------------------------------------------------
# Callback « activate » : retour immédiat, thread, timeout
# ---------------------------------------------------------------------------


def test_activate_retourne_immediatement_travail_en_thread(
    extension, tmp_path, monkeypatch
) -> None:
    """MAJEUR revue : le handler « activate » ne doit JAMAIS geler l'UI.

    Stub any2md qui dort 5 s : activate() doit retourner en < 1 s (travail
    déporté dans un thread), puis la conversion se termine en arrière-plan.
    """
    monkeypatch.chdir(tmp_path)
    fin = tmp_path / "any2md-termine"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": f'#!/bin/bash\nsleep 5\n/usr/bin/touch "{fin}"\n',
        },
    )

    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    item = _items(extension, [FakeFileInfo(str(fichier))])[0]

    debut = time.monotonic()
    thread = item.activate()
    duree_retour = time.monotonic() - debut

    assert (
        duree_retour < 1.0
    ), f"le handler a bloqué {duree_retour:.2f} s (UI Nautilus gelée !)"
    assert thread.is_alive(), "la conversion doit continuer en arrière-plan"
    thread.join(timeout=15)
    assert not thread.is_alive()
    assert fin.exists(), "la conversion de 5 s aurait dû se terminer en arrière-plan"


def test_timeout_tue_any2md_qui_pend_et_signale_l_echec(
    extension, tmp_path, monkeypatch
) -> None:
    """MAJEUR revue : un any2md qui pend est BORNE par un timeout explicite.

    Stub qui dort 5 s, timeout injecté à 1 s (constante surchargeable) :
    le processus est tué, l'échec est signalé via zenity (appelé depuis le
    thread, pas le handler), et le handler retournait immédiatement.
    """
    monkeypatch.chdir(tmp_path)
    fin = tmp_path / "any2md-termine"
    log_zenity = tmp_path / "zenity.log"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": f'#!/bin/bash\nsleep 5\n/usr/bin/touch "{fin}"\n',
            "zenity": f'#!/bin/bash\necho "$@" >> "{log_zenity}"\n',
        },
    )
    monkeypatch.setattr(extension, "TIMEOUT_CONVERSION_SECONDES", 1)

    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    item = _items(extension, [FakeFileInfo(str(fichier))])[0]

    debut = time.monotonic()
    thread = item.activate()
    assert time.monotonic() - debut < 1.0, "le handler doit retourner immédiatement"
    thread.join(timeout=15)
    duree_totale = time.monotonic() - debut
    assert not thread.is_alive()

    assert duree_totale < 4.5, (
        "any2md aurait dû être tué vers 1 s (timeout), pas attendre ses 5 s "
        f"(total : {duree_totale:.2f} s)"
    )
    assert not fin.exists(), "any2md tué par le timeout : il ne termine pas son sleep"
    assert log_zenity.exists(), "l'échec (timeout) doit être signalé via zenity"
    assert "note.txt" in log_zenity.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Callback « activate » : argv intacts, jamais de shell
# ---------------------------------------------------------------------------


def test_callback_appelle_any2md_en_liste_sans_shell(
    extension, tmp_path, monkeypatch
) -> None:
    """Le callback appelle subprocess.run(["any2md", "--", chemin]) SANS shell."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    appels = _fake_subprocess(monkeypatch, extension, _ok)
    _sans_zenity(monkeypatch, extension)

    item = _items(extension, [FakeFileInfo(str(fichier))])[0]
    _activer_et_attendre(item)

    assert len(appels) == 1
    args, kwargs = appels[0]
    assert args == ["any2md", "--", str(fichier)]
    assert not kwargs.get("shell"), "shell=True est INTERDIT"
    assert isinstance(args, list), "liste d'arguments exigée (pas une chaîne)"


def test_callback_multi_selection_sequentiel(extension, tmp_path, monkeypatch) -> None:
    """Multi-sélection : un appel any2md PAR fichier, dans l'ordre (séquentiel)."""
    noms = ["a.txt", "b.txt", "c.txt"]
    infos = []
    for nom in noms:
        chemin = tmp_path / nom
        chemin.write_text(f"contenu {nom}\n", encoding="utf-8")
        infos.append(FakeFileInfo(str(chemin)))
    appels = _fake_subprocess(monkeypatch, extension, _ok)
    _sans_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert [args for args, _ in appels] == [
        ["any2md", "--", str(tmp_path / nom)] for nom in noms
    ]


def test_callback_noms_pieges_transmis_intacts(
    extension, tmp_path, monkeypatch
) -> None:
    """Noms piégeux transmis INTACTS en argv, aucun shell, aucun PWNED.

    « $(touch PWNED) », backticks, espaces, « -f », « --help », newline :
    chacun arrive tel quel dans l'argv, précédé du séparateur « -- ».
    """
    monkeypatch.chdir(tmp_path)
    noms = [
        "$(touch PWNED)",
        "`touch PWNED`",
        "avec espaces.txt",
        "-f",
        "--help",
        "ligne1\nligne2.txt",
    ]
    work = tmp_path / "work"
    work.mkdir()
    for nom in noms:
        (work / nom).write_text("x\n", encoding="utf-8")
    appels = _fake_subprocess(monkeypatch, extension, _ok)
    _sans_zenity(monkeypatch, extension)

    infos = [FakeFileInfo(str(work / nom)) for nom in noms]
    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert [args for args, _ in appels] == [
        ["any2md", "--", str(work / nom)] for nom in noms
    ]
    for _, kwargs in appels:
        assert not kwargs.get("shell")
    # Aucune injection : aucun fichier PWNED, aucun fichier créé.
    assert not (work / "PWNED").exists()
    assert not (tmp_path / "PWNED").exists()
    assert sorted(p.name for p in work.iterdir()) == sorted(noms)


def test_callback_injection_bout_en_bout_avec_stub_any2md(
    extension, tmp_path, monkeypatch
) -> None:
    """Bout en bout RÉEL : subprocess.run non mocké, « any2md » remplacé par
    un stub qui journalise son argv (séparé par NUL). Aucun fichier PWNED ne
    doit être créé et chaque nom piégé doit arriver intact."""
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "argv.log"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": ('#!/bin/bash\nprintf \'%s\\0\' "$@" >> "$ANY2MD_ARGV_LOG"\n'),
        },
    )
    monkeypatch.setenv("ANY2MD_ARGV_LOG", str(log))
    _sans_zenity(monkeypatch, extension)

    noms = [
        "$(touch PWNED)",
        "`touch PWNED`",
        "avec espaces.txt",
        "-f",
        "--help",
        "ligne1\nligne2.txt",
    ]
    work = tmp_path / "work"
    work.mkdir()
    for nom in noms:
        (work / nom).write_text("x\n", encoding="utf-8")

    infos = [FakeFileInfo(str(work / nom)) for nom in noms]
    item = _items(extension, infos)[0]
    _activer_et_attendre(item, timeout=15)

    attendu = b"".join(b"--\0" + os.fsencode(str(work / nom)) + b"\0" for nom in noms)
    assert log.read_bytes() == attendu
    assert not (work / "PWNED").exists()
    assert not (tmp_path / "PWNED").exists()
    assert sorted(p.name for p in work.iterdir()) == sorted(noms)


# ---------------------------------------------------------------------------
# Callback « activate » : robustesse (non-UTF-8, échecs, zenity)
# ---------------------------------------------------------------------------


def test_callback_sortie_non_utf8_lot_complet_traite(
    extension, tmp_path, monkeypatch
) -> None:
    """MAJEUR revue : des octets non-UTF-8 sur stderr ne doivent PAS faire
    avorter le lot. Stub any2md : exit 1 + \\xff\\xfe sur stderr pour le
    fichier du MILIEU d'un lot de 3 → les 3 fichiers sont traités (dans
    l'ordre), l'échec est signalé via zenity, aucune exception ne propage.
    """
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "appels.log"
    log_zenity = tmp_path / "zenity.log"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": (
                "#!/bin/bash\n"
                f'echo "$2" >> "{log}"\n'
                + 'case "$2" in\n'
                + "  *ko.txt*) printf '\\xff\\xfe' >&2; exit 1 ;;\n"
                + "  *) exit 0 ;;\n"
                + "esac\n"
            ),
            "zenity": f'#!/bin/bash\necho "$@" >> "{log_zenity}"\n',
        },
    )

    noms = ["ok1.txt", "ko.txt", "ok2.txt"]
    infos = []
    for nom in noms:
        chemin = tmp_path / nom
        chemin.write_text("x\n", encoding="utf-8")
        infos.append(FakeFileInfo(str(chemin)))
    item = _items(extension, infos)[0]

    _activer_et_attendre(item, timeout=15)

    appels = log.read_text(encoding="utf-8").splitlines()
    assert appels == [
        str(tmp_path / nom) for nom in noms
    ], "les 3 fichiers doivent être traités, dans l'ordre (lot non avorté)"
    texte_zenity = log_zenity.read_text(encoding="utf-8")
    assert "ko.txt" in texte_zenity, "l'échec doit être signalé via zenity"
    assert "ok1.txt" not in texte_zenity


def test_callback_unicode_decode_error_interceptee_en_defense(
    extension, tmp_path, monkeypatch
) -> None:
    """Défense en profondeur : même si subprocess.run lève UnicodeDecodeError
    (sous-classe de ValueError), le lot continue et l'échec est signalé."""
    noms = ["ok1.txt", "ko.txt", "ok2.txt"]
    infos = []
    for nom in noms:
        chemin = tmp_path / nom
        chemin.write_text("x\n", encoding="utf-8")
        infos.append(FakeFileInfo(str(chemin)))

    def run_impl(args, kwargs):
        if args[-1].endswith("ko.txt"):
            raise UnicodeDecodeError("utf-8", b"\xff\xfe", 0, 1, "octet invalide")
        return subprocess.CompletedProcess(args, 0, "", "")

    appels = _fake_subprocess(monkeypatch, extension, run_impl)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    any2md_appels = [args for args, _ in appels if args[0] == "any2md"]
    assert len(any2md_appels) == 3, "le lot ne doit pas avorter"
    zenity_appels = [args for args, _ in appels if args[0] == "zenity"]
    assert len(zenity_appels) == 1, "UNE notification récapitulative attendue"


def test_callback_echec_any2md_sans_exception(extension, tmp_path, monkeypatch) -> None:
    """Code retour non nul : échec collecté, AUCUNE exception non maîtrisée ;
    sans zenity, rien de bloquant (aucun autre appel)."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")

    def echec(args, kwargs):
        return subprocess.CompletedProcess(args, 1, "", "erreur de conversion")

    appels = _fake_subprocess(monkeypatch, extension, echec)
    _sans_zenity(monkeypatch, extension)

    item = _items(extension, [FakeFileInfo(str(fichier))])[0]
    _activer_et_attendre(item)

    assert len(appels) == 1  # pas de zenity : un seul appel (any2md)


def test_callback_any2md_introuvable_gere(extension, tmp_path, monkeypatch) -> None:
    """any2md absent du PATH (OSError au lancement) : géré sans exception."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")

    def introuvable(args, kwargs):
        raise FileNotFoundError("any2md")

    _fake_subprocess(monkeypatch, extension, introuvable)
    _sans_zenity(monkeypatch, extension)

    item = _items(extension, [FakeFileInfo(str(fichier))])[0]
    _activer_et_attendre(item)


def test_callback_zenity_recapitulatif_si_disponible(
    extension, tmp_path, monkeypatch
) -> None:
    """Échecs + zenity disponible : UNE notification récapitulative listant
    les fichiers en échec (et seulement eux)."""
    noms = ["ok.txt", "ko.txt"]
    infos = []
    for nom in noms:
        chemin = tmp_path / nom
        chemin.write_text(f"contenu {nom}\n", encoding="utf-8")
        infos.append(FakeFileInfo(str(chemin)))

    def mixte(args, kwargs):
        if args[0] == "any2md" and args[-1].endswith("ko.txt"):
            return subprocess.CompletedProcess(args, 1, "", "boom")
        return subprocess.CompletedProcess(args, 0, "", "")

    appels = _fake_subprocess(monkeypatch, extension, mixte)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    zenity_appels = [args for args, _ in appels if args[0] == "zenity"]
    assert len(zenity_appels) == 1, "UNE notification récapitulative attendue"
    texte = " ".join(zenity_appels[0])
    assert "--error" in zenity_appels[0]
    assert "ko.txt" in texte
    assert "ok.txt" not in texte


def test_callback_succes_total_sans_zenity(extension, tmp_path, monkeypatch) -> None:
    """Toutes les conversions réussissent : aucune notification, même si
    zenity est disponible."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    appels = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, [FakeFileInfo(str(fichier))])[0]
    _activer_et_attendre(item)

    assert [args for args, _ in appels] == [["any2md", "--", str(fichier)]]
