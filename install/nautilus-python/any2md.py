# Extension Nautilus Python « Convertir en MD » (Lot 3b — intégration Linux).
#
# Chargée UNIQUEMENT par Nautilus, via le paquet python3-nautilus, depuis :
#   ~/.local/share/nautilus-python/extensions/any2md.py
#
# Elle ajoute l'option « Convertir en MD » DIRECTEMENT dans le menu
# contextuel (niveau racine, pas dans le sous-menu « Scripts ») :
#   clic droit sur un ou plusieurs fichiers → « Convertir en MD ».
#
# Sécurité : les chemins sont passés à la commande any2md sous forme de
# LISTE d'arguments (subprocess.run sans shell=True) — les noms de fichiers
# piégeux (« $(…) », backticks, « -f », espaces, newline…) sont transmis
# intacts et ne sont jamais interprétés. Le séparateur « -- » protège contre
# les noms commençant par un tiret.
#
# Robustesse UI : le handler « activate » RETOURNE IMMÉDIATEMENT — le
# travail est déporté dans un thread daemon (conversions séquentielles DANS
# le thread, notification zenity appelée depuis le thread) pour ne jamais
# geler l'interface Nautilus. Chaque conversion est bornée par un timeout
# explicite (TIMEOUT_CONVERSION_SECONDES) : un any2md qui pend est tué.
# La sortie d'any2md est décodée avec errors="replace" : des octets non
# UTF-8 ne font pas avorter le lot.
#
# Dépendances : python3-nautilus (modules gi.repository.Nautilus et
# gi.repository.GObject), Nautilus 43+ (API 4.x). zenity est OPTIONNEL :
# s'il est absent, les échecs de conversion ne produisent aucune
# notification (rien de bloquant).

import os
import shutil
import subprocess
import threading
from urllib.parse import unquote, urlsplit

import gi

try:
    # Nautilus 45+ expose l'API 4.1 ; repli sur 4.0 (Nautilus 43/44) pour
    # la compat multi-versions. ValueError : version non trouvée (constaté
    # avec le vrai gi de la machine) ; ImportError : cas gi capricieux.
    # Appelé AVANT « from gi.repository import Nautilus » : sans lui, gi
    # émet un PyGIWarning et charge une version par défaut incertaine.
    gi.require_version("Nautilus", "4.1")
except (ImportError, ValueError):
    gi.require_version("Nautilus", "4.0")

from gi.repository import GObject, Nautilus

NOM_ITEM = "Any2MD::convertir_en_md"
LABEL_ITEM = "Convertir en MD"
TIP_ITEM = "Convertit le(s) fichier(s) sélectionné(s) en Markdown (.md)"
ICONE_ITEM = "text-x-generic"  # icône sobre, présente dans les thèmes courants

# Borne explicite par conversion : un any2md qui pend (ou une très grosse
# conversion) est TUÉ au-delà de ce délai et signalé en échec, au lieu de
# pendre indéfiniment. Constante de module surchargeable (tests).
TIMEOUT_CONVERSION_SECONDES = 300


def _chemin_fichier_regulier_local(file_info):
    """Retourne le chemin local de ``file_info`` si c'est un fichier
    RÉGULIER LOCAL, sinon ``None``.

    Critères de retenue :
    - ce n'est PAS un répertoire ;
    - l'emplacement est LOCAL (schème « file ») — exclut trash://, ftp://,
      smb://, etc. ;
    - un chemin local est obtenable (get_location().get_path(), avec repli
      sur get_uri() si nécessaire).
    """
    # 1) Exclure les répertoires.
    try:
        if file_info.is_directory():
            return None
    except Exception:
        return None

    # 2) Exclure les emplacements non locaux. On cherche le schème via
    #    get_location().get_uri_scheme(), puis get_uri_scheme() du FileInfo,
    #    puis le préfixe de l'URI complète.
    location = None
    try:
        location = file_info.get_location()
    except Exception:
        location = None

    scheme = None
    if location is not None:
        try:
            scheme = location.get_uri_scheme()
        except Exception:
            scheme = None
    if scheme is None:
        try:
            scheme = file_info.get_uri_scheme()
        except Exception:
            scheme = None
    if scheme is None:
        try:
            uri = file_info.get_uri() or ""
        except Exception:
            uri = ""
        if uri.startswith("file://"):
            scheme = "file"
    if scheme != "file":
        return None

    # 3) Chemin local : get_location().get_path(), repli get_uri().
    if location is not None:
        try:
            chemin = location.get_path()
        except Exception:
            chemin = None
        if chemin:
            return chemin
    try:
        uri = file_info.get_uri() or ""
    except Exception:
        uri = ""
    if uri.startswith("file://"):
        # file:///chemin%20encodé → chemin décodé.
        return unquote(urlsplit(uri).path)
    return None


def _notifier_echecs(echecs):
    """Notification zenity RÉCAPITULATIVE des échecs, UNIQUEMENT si zenity
    est disponible. Sinon : rien (aucun blocage, aucune exception)."""
    if shutil.which("zenity") is None:
        return
    lignes = "\n".join(
        "• {} : {}".format(os.path.basename(chemin), detail)
        for chemin, detail in echecs
    )
    message = "Échec de conversion pour {} fichier(s) :\n{}".format(
        len(echecs), lignes
    )
    try:
        subprocess.run(
            ["zenity", "--error", "--title=Any2MD", "--text=" + message],
            check=False,
            capture_output=True,
            timeout=30,
        )
    except Exception:
        # Notification au mieux : ne jamais faire échouer le callback.
        pass


def _convertir(chemins):
    """Convertit SÉQUENTIELLEMENT chaque chemin via la commande any2md.

    Exécuté dans un thread déporté (jamais dans le handler « activate »).
    Les arguments sont passés en LISTE (jamais shell=True, jamais
d'eval/exec) : les noms de fichiers sont transmis intacts. Chaque appel est
    borné par TIMEOUT_CONVERSION_SECONDES (processus tué au-delà) et décodé
    avec errors="replace" (des octets non UTF-8 ne font pas avorter le lot).
    Les échecs sont collectés puis résumés dans une notification zenity si
    zenity est disponible.
    """
    timeout = TIMEOUT_CONVERSION_SECONDES
    echecs = []
    for chemin in chemins:
        try:
            resultat = subprocess.run(
                ["any2md", "--", chemin],
                check=False,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            # any2md a dépassé le délai : subprocess.run a tué le processus.
            echecs.append(
                (chemin, "délai de {} s dépassé (processus tué)".format(timeout))
            )
            continue
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            # OSError : any2md introuvable / lancement impossible.
            # SubprocessError : autres erreurs subprocess.
            # ValueError : couvre UnicodeDecodeError en défense (errors=
            # "replace" l'évite en pratique).
            echecs.append((chemin, "erreur : {}".format(exc)))
            continue
        if resultat.returncode != 0:
            detail = (resultat.stderr or resultat.stdout or "").strip()
            if not detail:
                detail = "code retour {}".format(resultat.returncode)
            echecs.append((chemin, detail))
    if echecs:
        _notifier_echecs(echecs)


class Any2MDMenuProvider(GObject.GObject, Nautilus.MenuProvider):
    """Fournit l'item « Convertir en MD » dans le menu contextuel Nautilus."""

    def __init__(self):
        super().__init__()

    def get_file_items(self, *args):
        """Construit l'item de menu pour la sélection courante.

        Compatible anciennes ET nouvelles API de nautilus-python : le
        DERNIER argument est toujours la liste des Nautilus.FileInfo ;
        certaines versions passent un « window » avant. L'item n'est
        affiché que si la sélection contient AU MOINS un fichier régulier
        local (multi-sélection supportée).
        """
        files = args[-1] if args else []
        chemins = []
        for file_info in files or []:
            chemin = _chemin_fichier_regulier_local(file_info)
            if chemin is not None:
                chemins.append(chemin)
        if not chemins:
            return []

        item = Nautilus.MenuItem(
            name=NOM_ITEM,
            label=LABEL_ITEM,
            tip=TIP_ITEM,
            icon=ICONE_ITEM,
        )

        def _on_activate(_item, *_args):
            # Travail DÉPORTÉ dans un thread daemon : le handler retourne
            # IMMÉDIATEMENT pour ne jamais geler l'UI Nautilus. Les
            # conversions restent séquentielles DANS le thread et zenity
            # (processus externe) est appelé depuis le thread, à la fin.
            # daemon=True : si Nautilus quitte en cours de conversion, le
            # thread est interrompu (pas de blocage à la fermeture).
            thread = threading.Thread(
                target=_convertir,
                args=(chemins,),
                name="any2md-conversion",
                daemon=True,
            )
            thread.start()
            return thread

        item.connect("activate", _on_activate)
        return [item]

    def get_background_items(self, *args):
        """Clic droit dans le VIDE (dossier courant) : AUCUN item — la
        conversion exige des fichiers sélectionnés. Implémenté explicitement
        car le stub d'interface Nautilus.MenuProvider lève TypeError s'il
        est invoqué sans surcharge (erreur journalisée par nautilus-python).
        Signature en *args pour la compat anciennes/nouvelles API."""
        return []
