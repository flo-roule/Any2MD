"""Tests de l'extension Nautilus Python « Convertir en MD » (Lots 3b + 3c).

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

- le handler RETOURNE IMMÉDIATEMENT ``None`` à Nautilus (travail déporté dans
  un thread daemon, conversions séquentielles DANS le thread, zenity appelé
  depuis le thread) ;
- un any2md qui pend est borné par un timeout explicite (constante
  surchargeable en test) : processus tué, échec signalé ;
- argv transmis intacts à ``any2md`` (liste d'arguments, jamais de shell),
  noms piégeux sans injection ;
- sortie non-UTF-8 d'any2md (UnicodeDecodeError) : le lot n'avorte pas ;
- échecs gérés sans exception non maîtrisée, notification zenity
  récapitulative uniquement si zenity existe.

Lot 3c (fenêtre de progression + Annuler + verrou anti-concurrence) :

- pilotage de ``zenity --progress --pulsate`` par pipes (lignes « # … » par
  fichier, stdin fermé en fin de lot), UNIQUEMENT avec des mocks ou un STUB
  zenity — JAMAIS le vrai binaire zenity (présente sur certaines machines) ;
- bouton Annuler : any2md passé à Popen (tuable), surveillance du poll()
  de zenity, lot arrêté + notification « annulée », timeout préservé ;
- repli silencieux si zenity absent (FileNotFoundError) ou si le pilotage
  zenity échoue en cours de route (la conversion ne doit jamais échouer
  à cause de la fenêtre) ;
- verrou anti-concurrence non bloquant (double-clic → un seul lot).
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import threading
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

        Retourne le résultat du callback pour que les tests vérifient
        le contrat de retour attendu par Nautilus.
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


def _activer(item):
    """Déclenche « activate » comme Nautilus et capture le thread de test.

    Le callback doit retourner ``None`` à Nautilus. Le thread est capturé
    uniquement pour que les tests puissent l'attendre, sans faire du retour
    du callback un contrat de production.
    """
    threads = []
    original_start = threading.Thread.start

    def start_capture(thread):
        resultat = original_start(thread)
        if thread.name == "any2md-conversion":
            threads.append(thread)
        return resultat

    threading.Thread.start = start_capture
    try:
        resultat = item.activate()
    finally:
        threading.Thread.start = original_start

    assert resultat is None, "le callback Nautilus doit retourner None"
    assert len(threads) <= 1, "une activation ne doit démarrer qu'un lot"
    return threads[0] if threads else None


def _activer_et_attendre(item, timeout: float = 10.0):
    """Déclenche « activate » puis attend la fin du thread de conversion."""
    thread = _activer(item)
    assert thread is not None, "le handler doit démarrer le thread de conversion"
    thread.join(timeout=timeout)
    assert not thread.is_alive(), "le thread de conversion n'a pas terminé à temps"
    return thread


class _FakeStdin:
    """stdin factice d'un Popen : enregistre les lignes écrites + état de
    fermeture (inspectable après coup, contrairement à io.StringIO fermé).

    ``lever_apres_lignes`` (optionnel) simule une panne du pipe : toute
    écriture à partir de ce nombre de lignes lève BrokenPipeError.
    ``lever_exception`` (optionnel) : exception levée à la prochaine
    écriture/flush (ex. BlockingIOError pour simuler un stdin non bloquant
    saturé, revue S14). ``tentatives`` compte les appels à write().
    ``fileno()`` retourne un VRAI fd (pair de pipe) pour que
    os.set_blocking() de l'extension fonctionne sur le factice.
    """

    def __init__(self):
        self.lignes = []
        self.closed = False
        self.lever_apres_lignes = None
        self.lever_exception = None
        self.tentatives = 0
        self._tampon = ""
        self._fd_lecture, self._fd_ecriture = os.pipe()

    def fileno(self):
        return self._fd_ecriture

    def _verifier_panne(self):
        if self.lever_exception is not None:
            raise self.lever_exception
        if (
            self.lever_apres_lignes is not None
            and len(self.lignes) >= self.lever_apres_lignes
        ):
            raise BrokenPipeError("pipe zenity cassé (simulé)")

    def write(self, texte):
        self.tentatives += 1
        if self.closed:
            raise ValueError("écriture dans un stdin fermé")
        self._verifier_panne()
        self._tampon += texte
        while "\n" in self._tampon:
            ligne, self._tampon = self._tampon.split("\n", 1)
            self.lignes.append(ligne)

    def flush(self):
        if self.closed:
            raise ValueError("flush d'un stdin fermé")
        self._verifier_panne()

    def close(self):
        self.closed = True
        # Garde anti double-close : les numéros de fd peuvent être RÉUTILISÉS
        # par un autre pipe entre deux close() — ne jamais refermer deux fois.
        if getattr(self, "_fds_fermees", False):
            return
        self._fds_fermees = True
        for fd in (self._fd_lecture, self._fd_ecriture):
            try:
                os.close(fd)
            except OSError:
                pass


class _FakeProcessus:
    """subprocess.Popen factice.

    - ``communicate()`` délègue à ``run_impl`` (qui retourne un
      ``subprocess.CompletedProcess`` ou lève une exception, comme les
      anciens ``run_impl`` de ces tests) et fixe ``returncode`` ;
    - ``stdin`` est un ``_FakeStdin`` quand ``stdin=PIPE`` est passé (fenêtre
      zenity --progress : les lignes « # … » pilotées sont inspectables) ;
    - ``poll()`` retourne ``returncode`` (None = encore vivant), sauf si un
      ``zenity_poll`` personnalisé est fourni (simuler un clic « Annuler » :
      retourner 1).
    """

    def __init__(self, args, kwargs, run_impl, zenity_poll=None):
        self.args = list(args)
        self.kwargs = dict(kwargs)
        self._run_impl = run_impl
        self._zenity_poll = zenity_poll
        self.returncode = None
        self.killed = False
        # PAS de pid réel : os.killpg(None, …) lèvera TypeError dans
        # _tuer_processus → repli sur proc.kill(). Surtout ne jamais mettre
        # un pid réel ici (risque de signaler un vrai groupe de processus).
        self.pid = None
        self.stdin = _FakeStdin() if kwargs.get("stdin") is not None else None
        self.stdout = None
        self.stderr = None

    def communicate(self, timeout=None):
        if self.returncode is not None:
            return ("", "")
        resultat = self._run_impl(self.args, self.kwargs)
        self.returncode = resultat.returncode
        return (resultat.stdout or "", resultat.stderr or "")

    def kill(self):
        self.killed = True
        self.returncode = -9

    def wait(self, timeout=None):
        return self.returncode

    def poll(self):
        if self._zenity_poll is not None:
            return self._zenity_poll(self)
        return self.returncode


class _JournalAppels(list):
    """Journal des appels subprocess : liste de tuples (args, kwargs), plus
    ``procs`` — les processus factices créés par Popen (stdin inspectable,
    drapeau ``killed``)."""

    def __init__(self):
        super().__init__()
        self.procs = []


def _fake_subprocess(
    monkeypatch, extension, run_impl, zenity_poll=None
) -> _JournalAppels:
    """Remplace extension.subprocess par un factice ; retourne le journal.

    Le factice expose ``run`` (notifications zenity), ``Popen`` (conversions
    any2md + fenêtre de progression zenity), ``PIPE``, ``SubprocessError`` et
    ``TimeoutExpired`` — comme le module subprocess réel pour l'extension.
    Chaque appel (run ou Popen) est journalisé ; les processus factices sont
    accessibles via ``journal.procs``.

    ``run_impl(args, kwargs)`` est appelé au premier ``communicate()`` de
    chaque processus : il retourne un ``subprocess.CompletedProcess`` ou lève
    une exception. ``zenity_poll(proc)`` (optionnel) personnalise le
    ``poll()`` de la fenêtre zenity --progress UNIQUEMENT, pour simuler un
    clic « Annuler » (retourner 1) ou une fenêtre vivante (retourner None).
    """
    journal = _JournalAppels()

    def fake_run(args, **kwargs):
        journal.append((list(args), dict(kwargs)))
        return run_impl(args, kwargs)

    def fake_popen(args, **kwargs):
        args = list(args)
        poll = None
        if zenity_poll is not None and args[:1] == ["zenity"] and "--progress" in args:
            poll = zenity_poll
        proc = _FakeProcessus(args, kwargs, run_impl, zenity_poll=poll)
        journal.append((proc.args, proc.kwargs))
        journal.procs.append(proc)
        return proc

    factice = types.SimpleNamespace(
        run=fake_run,
        Popen=fake_popen,
        PIPE=subprocess.PIPE,
        DEVNULL=subprocess.DEVNULL,
        SubprocessError=subprocess.SubprocessError,
        TimeoutExpired=subprocess.TimeoutExpired,
    )
    monkeypatch.setattr(extension, "subprocess", factice)
    return journal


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


def test_activate_retourne_none_et_travaille_en_thread(
    extension, tmp_path, monkeypatch
) -> None:
    """Le handler retourne ``None`` à Nautilus sans geler l'UI.

    Stub any2md qui dort 5 s : activate() doit retourner ``None`` en < 1 s
    (travail déporté dans un thread), puis la conversion se termine en
    arrière-plan. Le thread est capturé par le harnais de test pour être joint.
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
    # Sécurité : zenity est RÉELLEMENT installé sur certaines machines — on
    # l'interdit ici (aucune fenêtre, aucune notification) pour que ce test
    # ne lance JAMAIS le vrai binaire zenity.
    _sans_zenity(monkeypatch, extension)

    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    item = _items(extension, [FakeFileInfo(str(fichier))])[0]

    debut = time.monotonic()
    thread = _activer(item)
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
    thread = _activer(item)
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
    zenity_notifs = [
        args for args, _ in appels if args[0] == "zenity" and "--progress" not in args
    ]
    assert len(zenity_notifs) == 1, "UNE notification récapitulative attendue"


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

    zenity_notifs = [
        args for args, _ in appels if args[0] == "zenity" and "--progress" not in args
    ]
    assert len(zenity_notifs) == 1, "UNE notification récapitulative attendue"
    texte = " ".join(zenity_notifs[0])
    assert "--error" in zenity_notifs[0]
    assert "ko.txt" in texte
    assert "ok.txt" not in texte


def test_callback_succes_total_sans_zenity(extension, tmp_path, monkeypatch) -> None:
    """Toutes les conversions réussissent : aucune notification, même si
    zenity est disponible (la fenêtre de progression --progress n'est PAS
    une notification)."""
    fichier = tmp_path / "note.txt"
    fichier.write_text("Bonjour\n", encoding="utf-8")
    appels = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, [FakeFileInfo(str(fichier))])[0]
    _activer_et_attendre(item)

    any2md_appels = [args for args, _ in appels if args[0] == "any2md"]
    assert any2md_appels == [["any2md", "--", str(fichier)]]
    zenity_notifs = [
        args for args, _ in appels if args[0] == "zenity" and "--progress" not in args
    ]
    assert zenity_notifs == [], "succès total : aucune notification"


# ---------------------------------------------------------------------------
# Lot 3c — Fenêtre de progression zenity (pilotage par pipes, mocks)
# ---------------------------------------------------------------------------


def _infos_fichiers(tmp_path: Path, noms) -> list:
    """Crée les fichiers dans tmp_path et retourne les FakeFileInfo."""
    infos = []
    for nom in noms:
        chemin = tmp_path / nom
        chemin.write_text(f"contenu {nom}\n", encoding="utf-8")
        infos.append(FakeFileInfo(str(chemin)))
    return infos


def _procs_any2md(journal) -> list:
    return [p for p in journal.procs if p.args[0] == "any2md"]


def _procs_fenetre(journal) -> list:
    return [
        p for p in journal.procs if p.args[0] == "zenity" and "--progress" in p.args
    ]


def _notifs_zenity(journal) -> list:
    """Appels zenity HORS fenêtre de progression (notifications)."""
    return [
        args for args, _ in journal if args[0] == "zenity" and "--progress" not in args
    ]


def test_fenetre_progression_lignes_hash_par_fichier(
    extension, tmp_path, monkeypatch
) -> None:
    """Lot 3c : zenity est lancé avec --progress --pulsate (stdin=PIPE, sans
    --no-cancel) ; une ligne « # Conversion de « nom » (i/n) » est écrite
    dans l'ordre pour chaque fichier d'un lot de 3 ; stdin est fermé à la
    fin (fermeture de la fenêtre)."""
    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    fenetres = _procs_fenetre(journal)
    assert len(fenetres) == 1, "UNE fenêtre de progression attendue"
    fenetre = fenetres[0]
    assert "--progress" in fenetre.args
    assert "--pulsate" in fenetre.args, "barre animée (activité), pas de % réel"
    assert "--no-cancel" not in fenetre.args, "le bouton Annuler doit être visible"
    assert fenetre.kwargs.get("stdin") == subprocess.PIPE
    assert fenetre.stdin.lignes == [
        "# Conversion de « a.txt » (1/3)",
        "# Conversion de « b.txt » (2/3)",
        "# Conversion de « c.txt » (3/3)",
    ]
    assert fenetre.stdin.closed, "stdin fermé en fin de lot → fenêtre fermée"
    # Les conversions ont bien eu lieu, dans l'ordre.
    assert [p.args for p in _procs_any2md(journal)] == [
        ["any2md", "--", str(tmp_path / nom)] for nom in noms
    ]


def test_fenetre_absente_si_zenity_introuvable_au_popen(
    extension, tmp_path, monkeypatch
) -> None:
    """Lot 3c : zenity trouvé par which() mais FileNotFoundError au Popen →
    repli silencieux : conversion IDENTIQUE à avant, aucune exception, aucune
    fenêtre."""
    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    # Simule un zenity introuvable AU LANCEMENT (FileNotFoundError au Popen).
    factice = extension.subprocess
    vrai_popen = factice.Popen

    def popen(args, **kwargs):
        if list(args)[:1] == ["zenity"]:
            raise FileNotFoundError("zenity")
        return vrai_popen(args, **kwargs)

    factice.Popen = popen

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert _procs_fenetre(journal) == [], "aucune fenêtre si zenity introuvable"
    assert [p.args for p in _procs_any2md(journal)] == [
        ["any2md", "--", str(tmp_path / nom)] for nom in noms
    ], "conversion identique à avant"
    assert all(p.returncode == 0 for p in _procs_any2md(journal))


def test_fenetre_absente_si_zenity_hors_path(extension, tmp_path, monkeypatch) -> None:
    """Lot 3c : zenity absent du PATH (which → None) → aucune fenêtre, aucune
    notification, conversion normale."""
    noms = ["a.txt", "b.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _sans_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert _procs_fenetre(journal) == []
    assert _notifs_zenity(journal) == []
    assert len(_procs_any2md(journal)) == 2


def test_erreur_pilotage_zenity_en_cours_de_route(
    extension, tmp_path, monkeypatch
) -> None:
    """Lot 3c : une erreur de pilotage zenity en cours de route (pipe cassé :
    BrokenPipeError à l'écriture d'un label) ne doit JAMAIS faire échouer la
    conversion — le lot continue SANS fenêtre, sans exception de thread."""
    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)

    def zenity_poll(proc):
        # Après la 1re ligne pilotée, la fenêtre « casse » : la prochaine
        # écriture dans son stdin lèvera BrokenPipeError. Retour implicite
        # None : fenêtre vivante (pas d'Annuler).
        if proc.stdin.lignes:
            proc.stdin.lever_apres_lignes = 0

    journal = _fake_subprocess(monkeypatch, extension, _ok, zenity_poll=zenity_poll)
    _avec_zenity(monkeypatch, extension)

    erreurs_thread = []
    monkeypatch.setattr(
        threading, "excepthook", lambda args: erreurs_thread.append(args)
    )

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert erreurs_thread == [], "aucune exception ne doit sortir du thread"
    procs = _procs_any2md(journal)
    assert len(procs) == 3, "le lot continue malgré la fenêtre cassée"
    assert all(p.returncode == 0 for p in procs)
    fenetre = _procs_fenetre(journal)[0]
    assert fenetre.stdin.lignes == ["# Conversion de « a.txt » (1/3)"]
    assert _notifs_zenity(journal) == [], "aucun échec : pas de notification"


# ---------------------------------------------------------------------------
# Lot 3c — Bouton Annuler (mocks)
# ---------------------------------------------------------------------------


def test_annuler_en_cours_tue_any2md_et_arrete_le_lot(
    extension, tmp_path, monkeypatch
) -> None:
    """Lot 3c : clic « Annuler » simulé (poll() → 1) PENDANT la conversion →
    le processus any2md en cours est TUÉ, les fichiers suivants ne sont PAS
    convertis, et une notification « Conversion annulée » est émise."""
    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)

    def run_impl(args, kwargs):
        if args[0] == "any2md":
            # any2md qui pend : chaque sonde communicate() expire.
            raise subprocess.TimeoutExpired(args, 0.1)
        return subprocess.CompletedProcess(args, 0, "", "")

    def zenity_poll(proc):
        # Clic « Annuler » dès que le 1er label a été piloté.
        return 1 if proc.stdin.lignes else None

    journal = _fake_subprocess(
        monkeypatch, extension, run_impl, zenity_poll=zenity_poll
    )
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    procs = _procs_any2md(journal)
    assert len(procs) == 1, "lot arrêté : seul le 1er fichier a été lancé"
    assert procs[0].killed, "any2md en cours doit être TUÉ sur Annuler"
    assert procs[0].args == ["any2md", "--", str(tmp_path / "a.txt")]
    fenetre = _procs_fenetre(journal)[0]
    assert fenetre.stdin.lignes == ["# Conversion de « a.txt » (1/3)"]
    assert fenetre.stdin.closed, "fenêtre fermée proprement après annulation"
    notifs = _notifs_zenity(journal)
    assert len(notifs) == 1, "UNE notification d'annulation attendue"
    texte = " ".join(notifs[0]).lower()
    assert "annul" in texte


def test_annuler_des_le_debut_aucun_fichier_converti(
    extension, tmp_path, monkeypatch
) -> None:
    """Lot 3c : clic « Annuler » avant même le 1er fichier (poll() → 1
    immédiat) → aucun any2md lancé, notification « annulée »."""
    noms = ["a.txt", "b.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    journal = _fake_subprocess(monkeypatch, extension, _ok, zenity_poll=lambda proc: 1)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert _procs_any2md(journal) == [], "aucun fichier converti"
    notifs = _notifs_zenity(journal)
    assert len(notifs) == 1
    assert "annul" in " ".join(notifs[0]).lower()


# ---------------------------------------------------------------------------
# Lot 3c — Verrou anti-concurrence (double-clic)
# ---------------------------------------------------------------------------


def test_verrou_anti_concurrence_double_activation(
    extension, tmp_path, monkeypatch
) -> None:
    """Lot 3c (corrige le mineur « double-clic » du Lot 3b) : une 2e
    activation PENDANT une conversion est REFUSÉE (un seul lot lancé) ; le
    verrou est relâché en fin de lot → une 3e activation après coup
    fonctionne."""
    noms = ["a.txt", "b.txt"]
    infos = _infos_fichiers(tmp_path, noms)

    premier_lance = threading.Event()
    liberer = threading.Event()

    def run_impl(args, kwargs):
        if args[0] == "any2md":
            premier_lance.set()
            liberer.wait(timeout=5)
        return subprocess.CompletedProcess(args, 0, "", "")

    journal = _fake_subprocess(monkeypatch, extension, run_impl)
    _sans_zenity(monkeypatch, extension)

    item1 = _items(extension, infos)[0]
    item2 = _items(extension, infos)[0]

    thread1 = _activer(item1)
    assert thread1 is not None
    assert premier_lance.wait(timeout=5), "le 1er lot doit être en cours"

    thread2 = _activer(item2)  # double-clic pendant la conversion
    assert thread2 is None, "seconde activation refusée pendant le lot"

    liberer.set()
    thread1.join(timeout=5)
    assert not thread1.is_alive()
    assert len(_procs_any2md(journal)) == 2, "UN SEUL lot (2 fichiers) lancé"

    # Verrou relâché : une activation après la fin fonctionne.
    thread3 = _activer(item1)
    assert thread3 is not None, "le verrou doit être relâché après le lot"
    thread3.join(timeout=5)
    assert not thread3.is_alive()
    assert len(_procs_any2md(journal)) == 4


def test_notification_deja_en_cours_si_zenity_disponible(
    extension, monkeypatch
) -> None:
    """Lot 3c : activation refusée (verrou) + zenity disponible → notification
    « Conversion déjà en cours… » (émise hors du handler, dans un thread)."""
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    extension._notifier_deja_en_cours()

    # La notification est émise dans un thread daemon : on attend son appel.
    for _ in range(200):
        if _notifs_zenity(journal):
            break
        time.sleep(0.01)
    notifs = _notifs_zenity(journal)
    assert len(notifs) == 1
    texte = " ".join(notifs[0]).lower()
    assert "déjà en cours" in texte


# ---------------------------------------------------------------------------
# Lot 3c — Bout en bout avec un STUB zenity RÉEL (jamais le vrai zenity)
# ---------------------------------------------------------------------------


def _script_stub_zenity() -> str:
    """STUB zenity (script bash) pour les tests bout en bout — JAMAIS le vrai
    binaire zenity. Journalise argv + lignes lues sur stdin dans
    $ZENITY_STUB_LOG. ZENITY_STUB_CANCEL=1 simule un clic « Annuler »
    (exit 1) dès la 1re ligne lue, comme le vrai zenity --progress."""
    return (
        "#!/bin/bash\n"
        'log="$ZENITY_STUB_LOG"\n'
        'echo "ARGV: $*" >> "$log"\n'
        'if [ "${1:-}" = "--progress" ]; then\n'
        '    if [ "${ZENITY_STUB_CANCEL:-0}" = "1" ]; then\n'
        "        if IFS= read -r ligne; then\n"
        '            echo "STDIN: $ligne" >> "$log"\n'
        "        fi\n"
        "        exit 1\n"
        "    fi\n"
        "    while IFS= read -r ligne; do\n"
        '        echo "STDIN: $ligne" >> "$log"\n'
        "    done\n"
        '    echo "FIN-STDIN" >> "$log"\n'
        "fi\n"
        "exit 0\n"
    )


def test_bout_en_bout_fenetre_progression_stub_reel(
    extension, tmp_path, monkeypatch
) -> None:
    """BOUT EN BOUT avec un STUB zenity réel (script bash) + stub any2md :
    vérifie le pilotage RÉEL des pipes — argv --progress --pulsate, lignes
    « # Conversion de « nom » (i/n) » dans l'ordre, stdin fermé en fin de lot
    (le stub journalise FIN-STDIN à l'EOF). AUCUN vrai zenity lancé."""
    monkeypatch.chdir(tmp_path)
    log_zenity = tmp_path / "zenity.log"
    log_any2md = tmp_path / "any2md.log"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": '#!/bin/bash\necho "$2" >> "$ANY2MD_STUB_LOG"\nexit 0\n',
            "zenity": _script_stub_zenity(),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_LOG", str(log_zenity))
    monkeypatch.setenv("ANY2MD_STUB_LOG", str(log_any2md))

    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    item = _items(extension, infos)[0]
    _activer_et_attendre(item, timeout=15)

    texte = log_zenity.read_text(encoding="utf-8")
    assert "ARGV: --progress --pulsate" in texte
    lignes = [
        ligne[len("STDIN: ") :]
        for ligne in texte.splitlines()
        if ligne.startswith("STDIN: ")
    ]
    assert lignes == [
        "# Conversion de « a.txt » (1/3)",
        "# Conversion de « b.txt » (2/3)",
        "# Conversion de « c.txt » (3/3)",
    ]
    assert "FIN-STDIN" in texte, "stdin fermé en fin de lot (EOF côté stub)"
    assert texte.count("ARGV:") == 1, "succès total : pas de notification"
    assert log_any2md.read_text(encoding="utf-8").splitlines() == [
        str(tmp_path / nom) for nom in noms
    ]


def test_bout_en_bout_annuler_stub_reel(extension, tmp_path, monkeypatch) -> None:
    """BOUT EN BOUT Annuler : le stub zenity simule un clic « Annuler »
    (exit 1 après la 1re ligne lue) ; any2md (sleep 5) doit être TUÉ
    rapidement, le lot arrêté (pas de 2e fichier), et la notification
    « Conversion annulée » émise. AUCUN vrai zenity, aucun orphelin."""
    monkeypatch.chdir(tmp_path)
    log_zenity = tmp_path / "zenity.log"
    fin_any2md = tmp_path / "any2md-termine"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": ("#!/bin/bash\nsleep 5\n" '/usr/bin/touch "$ANY2MD_STUB_FIN"\n'),
            "zenity": _script_stub_zenity(),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_LOG", str(log_zenity))
    monkeypatch.setenv("ANY2MD_STUB_FIN", str(fin_any2md))
    monkeypatch.setenv("ZENITY_STUB_CANCEL", "1")

    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    item = _items(extension, infos)[0]

    debut = time.monotonic()
    _activer_et_attendre(item, timeout=15)
    duree = time.monotonic() - debut

    assert (
        duree < 4.0
    ), f"any2md (sleep 5) aurait dû être tué rapidement ({duree:.2f} s)"
    assert not fin_any2md.exists(), "any2md tué : il ne termine pas son sleep"
    texte = log_zenity.read_text(encoding="utf-8")
    assert "STDIN: # Conversion de « a.txt » (1/3)" in texte
    assert "(2/3)" not in texte, "lot arrêté : pas de 2e fichier"
    assert "annul" in texte.lower(), "notification « Conversion annulée »"


# ---------------------------------------------------------------------------
# Revue Lot 3c — scénarios de reproduction S5 / S7 / S8 / S12 / S13 / S14
# (tests d'abord : rouge contre le code sans correctifs, puis vert)
# ---------------------------------------------------------------------------


def _attendre_disparition(pids, timeout=3.0):
    """Retourne les pids ENCORE présents dans /proc après ``timeout`` s
    (vivants OU zombies). Liste vide = tous disparus (tués ET réapés)."""
    debut = time.monotonic()
    while True:
        restants = [p for p in pids if Path(f"/proc/{p}").exists()]
        if not restants or time.monotonic() - debut >= timeout:
            return restants
        time.sleep(0.05)


def _lire_pid(pidfile) -> int:
    return int(Path(pidfile).read_text(encoding="utf-8").strip())


def test_s5_annulation_tue_tout_le_groupe_de_processus(
    extension, tmp_path, monkeypatch
) -> None:
    """S5 (revue, MAJEUR) : any2md long avec un petit-enfant (sleep en
    arrière-plan qui hérite des pipes). Annulation → TOUT le groupe doit
    mourir (start_new_session + killpg), aucun survivant ni zombie.
    Vérifie les pids dans /proc. STUBS uniquement, jamais le vrai zenity."""
    monkeypatch.chdir(tmp_path)
    log_zenity = tmp_path / "zenity.log"
    pidfile_any2md = tmp_path / "pid-any2md"
    pidfile_enfant = tmp_path / "pid-enfant"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": (
                "#!/bin/bash\n"
                'echo $$ > "$ANY2MD_PIDFILE"\n'
                "sleep 30 &\n"
                'echo $! > "$ANY2MD_ENFANT_PIDFILE"\n'
                "wait\n"
            ),
            "zenity": _script_stub_zenity(),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_LOG", str(log_zenity))
    monkeypatch.setenv("ZENITY_STUB_CANCEL", "1")
    monkeypatch.setenv("ANY2MD_PIDFILE", str(pidfile_any2md))
    monkeypatch.setenv("ANY2MD_ENFANT_PIDFILE", str(pidfile_enfant))

    fichier = tmp_path / "gros.txt"
    fichier.write_text("x\n", encoding="utf-8")
    item = _items(extension, [FakeFileInfo(str(fichier))])[0]

    debut = time.monotonic()
    _activer_et_attendre(item, timeout=15)
    duree = time.monotonic() - debut
    assert duree < 5.0, f"annulation trop lente : {duree:.2f} s"

    pids = [_lire_pid(pidfile_any2md), _lire_pid(pidfile_enfant)]
    restants = _attendre_disparition(pids, timeout=3.0)
    assert restants == [], (
        f"processus survivants ou zombies après Annuler : {restants} — "
        "killpg doit tuer TOUT le groupe, pas seulement le fils direct"
    )


def test_s7_exception_inattendue_filet_notification_verrou(
    extension, tmp_path, monkeypatch
) -> None:
    """S7 (revue, mineur) : erreur INATTENDUE dans le thread (Popen levant
    RuntimeError, hors des exceptions métier attrapées) → filet de sécurité :
    notification générique « Erreur inattendue… », verrou relâché, aucune
    exception ne sort du thread (échec silencieux interdit)."""
    noms = ["a.txt", "b.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    def popen_qui_leve(args, **kwargs):
        raise RuntimeError("boom inattendu (simulé)")

    extension.subprocess.Popen = popen_qui_leve

    erreurs_thread = []
    monkeypatch.setattr(
        threading, "excepthook", lambda args: erreurs_thread.append(args)
    )

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert erreurs_thread == [], "aucune exception ne doit sortir du thread"
    for _ in range(200):
        if _notifs_zenity(journal):
            break
        time.sleep(0.01)
    notifs = _notifs_zenity(journal)
    assert len(notifs) == 1, "UNE notification générique attendue"
    assert "inattendue" in " ".join(notifs[0]).lower()
    assert extension._VERROU_CONVERSION.acquire(blocking=False), "verrou relâché"
    extension._VERROU_CONVERSION.release()
    # Suivi zombie : le filet ne doit laisser aucune trace de processus.
    assert getattr(extension, "_PROCESSUS_EN_COURS", None) is None


def test_s8_start_qui_leve_verrou_relache_activation_ulterieure(
    extension, tmp_path, monkeypatch
) -> None:
    """S8 (revue, MAJEUR) : Thread.start() lève → l'exception ne doit PAS
    propagager dans Nautilus, le verrou doit être relâché (sinon toutes les
    conversions suivantes seraient refusées), notification d'erreur
    contrôlée, et une activation ultérieure fonctionne."""
    noms = ["a.txt"]
    infos = _infos_fichiers(tmp_path, noms)
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    original_start = threading.Thread.start
    appels = {"n": 0}

    def start_qui_leve_une_fois(self):
        appels["n"] += 1
        if appels["n"] == 1:
            raise RuntimeError("boom start (simulé)")
        return original_start(self)

    monkeypatch.setattr(threading.Thread, "start", start_qui_leve_une_fois)

    item = _items(extension, infos)[0]

    erreur_propagee = None
    try:
        thread1 = _activer(item)
    except Exception as exc:  # noqa: BLE001 — c'est précisément ce qu'on traque
        erreur_propagee = exc
        thread1 = None
    assert (
        erreur_propagee is None
    ), f"aucune exception ne doit propagager dans Nautilus : {erreur_propagee!r}"
    assert thread1 is None, "activation en échec : pas de thread démarré"

    # Notification d'erreur contrôlée (émise dans un thread daemon).
    for _ in range(200):
        if _notifs_zenity(journal):
            break
        time.sleep(0.01)
    notifs = _notifs_zenity(journal)
    assert len(notifs) == 1, "UNE notification d'erreur attendue"
    assert "inattendue" in " ".join(notifs[0]).lower()

    # Verrou relâché : acquisition directe possible…
    assert extension._VERROU_CONVERSION.acquire(blocking=False)
    extension._VERROU_CONVERSION.release()
    # …et une activation ultérieure fonctionne (start réussit cette fois).
    thread2 = _activer(item)
    assert thread2 is not None, "le verrou doit être relâché après l'échec"
    thread2.join(timeout=5)
    assert not thread2.is_alive()
    assert len(_procs_any2md(journal)) == 1


def test_s12_label_zenity_sanitise_les_newlines(
    extension, tmp_path, monkeypatch
) -> None:
    """S12 (revue, mineur) : un nom de fichier contenant des newlines ne doit
    pas injecter de lignes nues dans le flux stdin de zenity --progress (une
    ligne nue NUMÉRIQUE serait lue comme un POURCENTAGE). Le label doit être
    une SEULE ligne, newlines/retours chariot remplacés par des espaces."""
    nom_piege = "ligne1\n50\nligne2.txt"
    infos = _infos_fichiers(tmp_path, [nom_piege])
    journal = _fake_subprocess(monkeypatch, extension, _ok)
    _avec_zenity(monkeypatch, extension)

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    fenetre = _procs_fenetre(journal)[0]
    assert fenetre.stdin.lignes == [
        "# Conversion de « ligne1 50 ligne2.txt » (1/1)"
    ], "UNE seule ligne « # … », aucune ligne nue injectée"


def test_s12_bout_en_bout_label_sanitise_stub_reel(
    extension, tmp_path, monkeypatch
) -> None:
    """S12 bout en bout : stub zenity réel journalisant les lignes lues sur
    stdin — UNE seule ligne « # … » avec espaces, aucune ligne nue « 50 »."""
    monkeypatch.chdir(tmp_path)
    log_zenity = tmp_path / "zenity.log"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": "#!/bin/bash\nexit 0\n",
            "zenity": _script_stub_zenity(),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_LOG", str(log_zenity))

    nom_piege = "ligne1\n50\nligne2.txt"
    infos = _infos_fichiers(tmp_path, [nom_piege])
    item = _items(extension, infos)[0]
    _activer_et_attendre(item, timeout=15)

    texte = log_zenity.read_text(encoding="utf-8")
    lignes_stdin = [l for l in texte.splitlines() if l.startswith("STDIN: ")]
    assert lignes_stdin == ["STDIN: # Conversion de « ligne1 50 ligne2.txt » (1/1)"]
    assert "STDIN: 50" not in texte, "aucune ligne nue numérique injectée"


def test_s13_fermer_reape_zenity_qui_ignore_eof(
    extension, tmp_path, monkeypatch
) -> None:
    """S13 (revue, MAJEUR) : zenity qui IGNORE l'EOF (ne lit pas, ne se
    termine pas). fermer() doit le tuer PUIS le réaper (wait borné après
    kill) — sans le second wait(), le zenity tué resterait en état Z
    (zombie enfant du processus Nautilus). Vérifie /proc : le pid doit avoir
    DISPARU. STUBS uniquement."""
    monkeypatch.chdir(tmp_path)
    pidfile = tmp_path / "pid-zenity"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": "#!/bin/bash\nexit 0\n",
            "zenity": (
                "#!/bin/bash\n"
                'echo $$ > "$ZENITY_STUB_PIDFILE"\n'
                "# ignore stdin et l'EOF : ne lit jamais, ne se termine pas\n"
                "sleep 30\n"
            ),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_PIDFILE", str(pidfile))
    # Fermeture bornée courte pour garder le test rapide (constante
    # surchargeable, comme TIMEOUT_CONVERSION_SECONDES). raising=False :
    # en phase « rouge » (constante absente) le code utilise son défaut.
    monkeypatch.setattr(
        extension, "TIMEOUT_FERMETURE_ZENITY_SECONDES", 0.5, raising=False
    )

    fichier = tmp_path / "note.txt"
    fichier.write_text("x\n", encoding="utf-8")
    item = _items(extension, [FakeFileInfo(str(fichier))])[0]

    debut = time.monotonic()
    _activer_et_attendre(item, timeout=20)
    duree = time.monotonic() - debut
    assert duree < 15, f"fermeture non bornée : {duree:.2f} s"

    pid = _lire_pid(pidfile)
    restants = _attendre_disparition([pid], timeout=3.0)
    assert restants == [], (
        f"zenity pid {pid} toujours dans /proc (zombie ou vivant) : "
        "kill() sans wait() derrière laisse un zombie"
    )


def _script_stub_zenity_ne_lit_pas() -> str:
    """STUB zenity (python) pour S14 : réduit le tampon de son pipe stdin au
    minimum (4096 octets, avec réessais tant que des données sont présentes)
    puis ne lit JAMAIS stdin. Surveille l'EOF (POLLHUP) SANS lire : journalise
    EOF-PRECOCE si l'extension ferme stdin en cours de lot (abandon du
    pilotage), PAS-EOF sinon. Journalise son pid et ses argv."""
    return (
        "#!/usr/bin/python3\n"
        "import fcntl, os, select, sys, time\n"
        "log = os.environ['ZENITY_STUB_LOG']\n"
        "with open(os.environ['ZENITY_STUB_PIDFILE'], 'w') as f:\n"
        "    f.write(str(os.getpid()))\n"
        "with open(log, 'a') as f:\n"
        "    f.write('ARGV: ' + ' '.join(sys.argv[1:]) + '\\n')\n"
        "if '--progress' in sys.argv:\n"
        "    reduit = False\n"
        "    for _ in range(40):\n"
        "        try:\n"
        "            fcntl.fcntl(0, fcntl.F_SETPIPE_SZ, 4096)\n"
        "            reduit = True\n"
        "            break\n"
        "        except OSError:\n"
        "            time.sleep(0.05)\n"
        "    with open(log, 'a') as f:\n"
        "        f.write('PIPE-REDUIT\\n' if reduit else 'PIPE-REDUCTION-ECHOUEE\\n')\n"
        "    poller = select.poll()\n"
        "    poller.register(0, select.POLLIN | select.POLLHUP)\n"
        "    debut = time.monotonic()\n"
        "    eof = False\n"
        "    while time.monotonic() - debut < 25:\n"
        "        for fd, ev in poller.poll(200):\n"
        "            if ev & select.POLLHUP:\n"
        "                eof = True\n"
        "        if eof:\n"
        "            break\n"
        "        time.sleep(0.05)\n"
        "    with open(log, 'a') as f:\n"
        "        f.write('EOF-PRECOCE\\n' if eof else 'PAS-EOF\\n')\n"
        "sys.exit(0)\n"
    )


def test_s14_stdin_non_bloquant_zenity_qui_ne_lit_pas(
    extension, tmp_path, monkeypatch
) -> None:
    """S14 (revue, MAJEUR) : zenity qui ne lit JAMAIS son stdin, pipe réduit
    à 4096 octets. Sans stdin non bloquant, l'écriture du label PEND le
    thread de conversion (jusqu'à la mort de zenity). Avec le correctif :
    BlockingIOError → abandon du pilotage (stdin fermé), lot borné,
    conversion COMPLÈTE, verrou relâché, zenity réapté. STUBS uniquement."""
    monkeypatch.chdir(tmp_path)
    log_zenity = tmp_path / "zenity.log"
    log_any2md = tmp_path / "any2md.log"
    pidfile = tmp_path / "pid-zenity"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": (
                "#!/bin/bash\n"
                'echo "$2" >> "$ANY2MD_STUB_LOG"\n'
                "sleep 0.08\n"
                "exit 0\n"
            ),
            "zenity": _script_stub_zenity_ne_lit_pas(),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_LOG", str(log_zenity))
    monkeypatch.setenv("ZENITY_STUB_PIDFILE", str(pidfile))
    monkeypatch.setenv("ANY2MD_STUB_LOG", str(log_any2md))
    monkeypatch.setattr(
        extension, "TIMEOUT_FERMETURE_ZENITY_SECONDES", 0.5, raising=False
    )

    # 30 fichiers aux noms longs : ~220 octets de label chacun, ~6,6 Ko au
    # total > pipe de 4096 octets → saturation garantie si le stub a réduit.
    noms = [f"f{i:02d}-{'x' * 180}.txt" for i in range(30)]
    infos = _infos_fichiers(tmp_path, noms)
    item = _items(extension, infos)[0]

    debut = time.monotonic()
    thread = _activer(item)
    assert thread is not None
    thread.join(timeout=30)
    duree = time.monotonic() - debut
    assert not thread.is_alive(), "le thread de conversion est resté pendu"
    assert duree < 10.0, (
        f"lot non borné ({duree:.2f} s) : écriture stdin bloquante ? "
        "(zenity ne lit pas, pipe plein)"
    )

    texte = log_zenity.read_text(encoding="utf-8")
    assert "PIPE-REDUIT" in texte, "le stub n'a pas réduit le pipe (test invalide)"
    assert "EOF-PRECOCE" in texte, (
        "l'extension n'a pas abandonné le pilotage : elle aurait dû fermer "
        "stdin dès le BlockingIOError (stdin non bloquant)"
    )
    convertis = log_any2md.read_text(encoding="utf-8").splitlines()
    assert convertis == [str(tmp_path / nom) for nom in noms], "conversion complète"
    assert extension._VERROU_CONVERSION.acquire(blocking=False)
    extension._VERROU_CONVERSION.release()
    pid = _lire_pid(pidfile)
    assert _attendre_disparition([pid], timeout=3.0) == [], "zenity réapté"


def test_s14_mock_blockingioerror_abandon_definitif(
    extension, tmp_path, monkeypatch
) -> None:
    """S14 (mock, déterministe) : BlockingIOError à l'écriture du label →
    abandon DÉFINITIF du pilotage (plus aucune tentative d'écriture pour les
    fichiers suivants), conversion complète, aucune exception de thread."""
    noms = ["a.txt", "b.txt", "c.txt"]
    infos = _infos_fichiers(tmp_path, noms)

    def zenity_poll(proc):
        # Après la 1re ligne, le stdin « sature » : la prochaine écriture
        # lèvera BlockingIOError (stdin non bloquant, zenity ne lit pas).
        if proc.stdin.lignes:
            proc.stdin.lever_exception = BlockingIOError(11, "EAGAIN (simulé)")

    journal = _fake_subprocess(monkeypatch, extension, _ok, zenity_poll=zenity_poll)
    _avec_zenity(monkeypatch, extension)
    erreurs = []
    monkeypatch.setattr(threading, "excepthook", lambda args: erreurs.append(args))

    item = _items(extension, infos)[0]
    _activer_et_attendre(item)

    assert erreurs == []
    procs = _procs_any2md(journal)
    assert len(procs) == 3 and all(p.returncode == 0 for p in procs)
    fenetre = _procs_fenetre(journal)[0]
    assert fenetre.stdin.tentatives == 2, (
        "abandon définitif : 2 tentatives (1re OK, 2e BlockingIOError), "
        "aucune pour le 3e fichier"
    )
    assert fenetre.stdin.lignes == ["# Conversion de « a.txt » (1/3)"]


def test_filet_exception_en_cours_tue_et_reape_any2md(
    extension, tmp_path, monkeypatch
) -> None:
    """Suivi zombie (arbitrage agent principal) : any2md DÉJÀ lancé (stub qui
    dort, avec un petit-enfant sleep en arrière-plan), puis une exception
    INATTENDUE survient en plein communicate (time.monotonic patché pour
    lever RuntimeError à la 2e sonde) → après le filet : processus mort ET
    réapté (vérif /proc — un zombie y serait encore listé — petit-enfant
    compris via killpg), verrou relâché, notification émise, trace effacée.
    STUBS uniquement, jamais le vrai zenity."""
    monkeypatch.chdir(tmp_path)
    log_zenity = tmp_path / "zenity.log"
    pidfile_any2md = tmp_path / "pid-any2md"
    pidfile_enfant = tmp_path / "pid-enfant"
    _installer_stub_bin(
        tmp_path,
        monkeypatch,
        {
            "any2md": (
                "#!/bin/bash\n"
                'echo $$ > "$ANY2MD_PIDFILE"\n'
                "sleep 30 &\n"
                'echo $! > "$ANY2MD_ENFANT_PIDFILE"\n'
                "wait\n"
            ),
            "zenity": _script_stub_zenity(),
        },
    )
    monkeypatch.setenv("ZENITY_STUB_LOG", str(log_zenity))
    monkeypatch.setenv("ANY2MD_PIDFILE", str(pidfile_any2md))
    monkeypatch.setenv("ANY2MD_ENFANT_PIDFILE", str(pidfile_enfant))

    # Exception inattendue EN PLEIN communicate : time.monotonic lève au 3e
    # appel (1er = « debut », 2e = 1re sonde de surveillance, 3e = 2e sonde →
    # boom pendant que any2md dort et que communicate vient d'expirer).
    vrai_monotonic = time.monotonic
    appels = {"n": 0}

    def monotonic_qui_leve():
        appels["n"] += 1
        if appels["n"] >= 3:
            raise RuntimeError("boom inattendu en plein communicate (simulé)")
        return vrai_monotonic()

    monkeypatch.setattr(
        extension, "time", types.SimpleNamespace(monotonic=monotonic_qui_leve)
    )

    erreurs_thread = []
    monkeypatch.setattr(
        threading, "excepthook", lambda args: erreurs_thread.append(args)
    )

    fichier = tmp_path / "gros.txt"
    fichier.write_text("x\n", encoding="utf-8")
    item = _items(extension, [FakeFileInfo(str(fichier))])[0]

    debut = time.monotonic()
    _activer_et_attendre(item, timeout=15)
    duree = time.monotonic() - debut
    assert duree < 10.0, f"filet non borné : {duree:.2f} s"
    assert erreurs_thread == [], "le filet avale l'exception : rien ne sort du thread"

    # Notification générique émise (dans un thread daemon : on attend son
    # appel en relisant le journal du stub).
    texte = ""
    for _ in range(200):
        texte = log_zenity.read_text(encoding="utf-8")
        if "inattendue" in texte.lower():
            break
        time.sleep(0.01)
    assert "inattendue" in texte.lower(), "notification « Erreur inattendue »"

    # Processus any2md (et son petit-enfant) mort ET réapté : absents de
    # /proc (un zombie y serait encore listé en état Z).
    pids = [_lire_pid(pidfile_any2md), _lire_pid(pidfile_enfant)]
    restants = _attendre_disparition(pids, timeout=3.0)
    assert restants == [], (
        f"processus non tués/réapés par le filet : {restants} "
        "(vivants ou zombies dans /proc)"
    )
    # Verrou relâché + trace de suivi effacée.
    assert extension._VERROU_CONVERSION.acquire(blocking=False)
    extension._VERROU_CONVERSION.release()
    assert getattr(extension, "_PROCESSUS_EN_COURS", None) is None
