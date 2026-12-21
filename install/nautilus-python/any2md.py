# Extension Nautilus Python « Convertir en MD » (Lots 3b/3c — intégration Linux).
#
# Chargée UNIQUEMENT par Nautilus, via le paquet python3-nautilus, depuis :
#   ~/.local/share/nautilus-python/extensions/any2md.py
#
# Elle ajoute l'option « Convertir en MD » DIRECTEMENT dans le menu
# contextuel (niveau racine, pas dans le sous-menu « Scripts ») :
#   clic droit sur un ou plusieurs fichiers → « Convertir en MD ».
#
# Sécurité : les chemins sont passés à la commande any2md sous forme de
# LISTE d'arguments (subprocess.Popen sans shell=True) — les noms de fichiers
# piégeux (« $(…) », backticks, « -f », espaces, newline…) sont transmis
# intacts et ne sont jamais interprétés. Le séparateur « -- » protège contre
# les noms commençant par un tiret.
#
# Robustesse UI : le handler « activate » RETOURNE IMMÉDIATEMENT — le
# travail est déporté dans un thread daemon (conversions séquentielles DANS
# le thread, zenity appelé depuis le thread) pour ne jamais geler
# l'interface Nautilus. Chaque conversion est bornée par un timeout
# explicite (TIMEOUT_CONVERSION_SECONDES) : un any2md qui pend est tué.
# La sortie d'any2md est décodée avec errors="replace" : des octets non
# UTF-8 ne font pas avorter le lot.
#
# Lot 3c — progression visuelle et annulation :
# - PENDANT la conversion, une fenêtre « zenity --progress --pulsate »
#   est pilotée par pipes depuis le thread de conversion (jamais depuis le
#   handler Nautilus). Fonctionnement de zenity --progress :
#     * une ligne « # texte » écrite sur son stdin met à jour le label ;
#     * fermer son stdin ferme la fenêtre (zenity se termine alors en 0) ;
#     * un clic sur le bouton Annuler termine zenity avec le code 1.
#   La barre est animée (--pulsate) : any2md n'expose pas de progression
#   interne, il n'y a donc PAS de pourcentage réel. Le label indique
#   « Conversion de « nom » (i/n) », mis à jour à chaque fichier.
# - Bouton Annuler : any2md est lancé avec subprocess.Popen (tuable) ; le
#   thread surveille le poll() de zenity entre les fichiers et pendant
#   l'attente (sondes communicate(timeout=…)). Si zenity se termine avec
#   le code 1, le processus any2md en cours est tué, les fichiers suivants
#   ne sont PAS convertis, et une notification « Conversion annulée » est
#   émise. Le timeout de 300 s est préservé (processus tué au-delà).
# - Verrou anti-concurrence (corrige le mineur « double-clic » du Lot 3b) :
#   un threading.Lock non bloquant au niveau module — une activation pendant
#   une conversion en cours est refusée (notification si zenity dispo).
# - Repli silencieux : si zenity est absent (ou si le pilotage de la fenêtre
#   échoue pour une raison quelconque), la conversion se déroule à
#   l'identique, sans fenêtre. Toute erreur de pilotage zenity est attrapée
#   défensivement : elle ne fait JAMAIS échouer la conversion elle-même.
#
# Durcissements issue de revue (S5/S7/S8/S12/S13/S14) :
# - stdin de zenity en NON BLOQUANT (os.set_blocking) : si zenity ne lit pas,
#   BlockingIOError → abandon définitif du pilotage, jamais de blocage ;
# - labels assainis (newlines → espaces) : pas d'injection de ligne nue
#   numérique (interprétée comme pourcentage par zenity) ;
# - any2md lancé en start_new_session=True et tué par killpg : tout le
#   groupe de processus meurt à l'Annuler/timeout, petits-enfants compris ;
# - fermer() réape zenity après kill() (wait borné) : pas de zombie ;
# - filet « except Exception » dans le thread (notification générique) et
#   try/except autour du démarrage du thread (verrou relâché, pas
#   d'exception propagée dans Nautilus) ;
# - suivi du processus any2md en cours (_PROCESSUS_EN_COURS) : le filet tue
#   ET réape le processus si une exception inattendue survient en plein
#   communicate() — plus aucun chemin ne laisse de processus vivant ou
#   zombie (investigation zombie).
#
# Dépendances : python3-nautilus (modules gi.repository.Nautilus et
# gi.repository.GObject), Nautilus 43+ (API 4.x). zenity est OPTIONNEL :
# s'il est absent, aucune fenêtre ni notification (rien de bloquant).

import os
import shutil
import signal
import subprocess
import threading
import time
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

# Période des sondes pendant l'attente d'any2md : entre deux sondes, le
# thread surveille le bouton Annuler (poll de la fenêtre zenity) et le
# timeout. 0,1 s : réactif sans busy-wait.
INTERVALLE_SURVEILLANCE_SECONDES = 0.1

# Borne de fermeture de la fenêtre zenity (revue, S13) : attendre la fin de
# zenity après fermeture de stdin, puis — s'il ignore l'EOF — le tuer ET le
# réaper, chaque attente bornée par ce délai. Constante de module
# surchargeable (tests), comme TIMEOUT_CONVERSION_SECONDES.
TIMEOUT_FERMETURE_ZENITY_SECONDES = 5

# Verrou anti-concurrence (Lot 3c) : UNE SEULE conversion à la fois.
# Acquisition NON bloquante dans le handler « activate » (un double-clic ne
# lance pas un second lot) ; relâché dans un « finally » par le thread.
_VERROU_CONVERSION = threading.Lock()

# Suivi du processus any2md EN COURS (revue — investigation zombie) : affecté
# au lancement dans _convertir, effacé dès que le processus est réapté.
# Sert au filet de _convertir_et_liberer pour tuer ET réaper le processus si
# une exception inattendue survient en plein communicate() — sans cela, le
# processus resterait vivant, ou deviendrait un zombie enfant de Nautilus.
# AUCUN verrou nécessaire : seul le thread de conversion y accède (le filet
# s'exécute dans CE MÊME thread, puisque _convertir_et_liberer appelle
# _convertir synchroniquement, et _VERROU_CONVERSION garantit qu'il n'y a
# qu'un thread de conversion à la fois) ; le handler Nautilus et les threads
# de notification n'y touchent pas.
_PROCESSUS_EN_COURS = None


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


class _FenetreProgression:
    """Pilote la fenêtre « zenity --progress --pulsate » pendant la conversion.

    Fonctionnement de zenity --progress (le pilotage est entièrement par
    pipes, documenté ici) :
    - une ligne « # texte » écrite sur le stdin de zenity met à jour le
      label de la fenêtre ;
    - fermer le stdin ferme la fenêtre (zenity se termine alors avec le
      code 0) ;
    - un clic sur le bouton Annuler termine zenity avec le code 1.

    TOUTES les méthodes sont défensives : une erreur de pilotage (pipe
    cassé, zenity mort, …) ne doit JAMAIS faire échouer la conversion
    elle-même — la fenêtre est alors simplement abandonnée.
    """

    def __init__(self, processus):
        self._proc = processus
        self._abandonnee = False

    @classmethod
    def ouvrir(cls):
        """Ouvre la fenêtre de progression ; retourne None si zenity est
        absent ou si le lancement échoue (repli silencieux, sans fenêtre).

        Appelée depuis le THREAD de conversion, jamais depuis le handler
        Nautilus. Sans --no-cancel : le bouton Annuler reste visible.
        """
        processus = None
        try:
            if shutil.which("zenity") is None:
                return None
            processus = subprocess.Popen(
                [
                    "zenity",
                    "--progress",
                    "--pulsate",
                    "--width=420",
                    "--text=Conversion en Markdown…",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            # stdin en mode NON BLOQUANT (revue, S14) : si zenity ne lit pas
            # son stdin (fenêtre figée), une écriture BLOQUANTE pendrait le
            # thread de conversion indéfiniment. En non bloquant,
            # write/flush lève BlockingIOError quand le pipe est plein →
            # mettre_a_jour abandonne alors le pilotage (fermeture propre).
            # Aucun thread supplémentaire, aucun blocage possible.
            os.set_blocking(processus.stdin.fileno(), False)
        except Exception:
            # FileNotFoundError (zenity introuvable), PermissionError, stdin
            # non configurab le, ou toute autre erreur : repli sans fenêtre.
            # Si le processus a été lancé, on le tue et on le réape.
            if processus is not None:
                try:
                    processus.kill()
                except Exception:
                    pass
                try:
                    processus.wait(timeout=TIMEOUT_FERMETURE_ZENITY_SECONDES)
                except Exception:
                    pass
            return None
        return cls(processus)

    def mettre_a_jour(self, texte):
        """Met à jour le label : écrit « # texte » sur le stdin de zenity.

        Les newlines et retours chariot sont remplacés par des espaces
        (revue, S12) : une ligne nue NUMÉRIQUE dans le flux stdin de
        zenity --progress serait interprétée comme un POURCENTAGE.
        """
        if self._abandonnee:
            return
        texte = texte.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
        try:
            self._proc.stdin.write("# " + texte + "\n")
            self._proc.stdin.flush()
        except Exception:
            # Pipe cassé, ou stdin non bloquant saturé (BlockingIOError :
            # zenity ne lit pas — revue, S14) : ABANDON DÉFINITIF du
            # pilotage zenity pour ce lot. Fermeture défensive IMMÉDIATE
            # (sans attente) ; le réap complet a lieu dans fermer().
            self._abandonnee = True
            try:
                if self._proc.stdin is not None:
                    self._proc.stdin.close()
            except Exception:
                pass

    def annulee(self):
        """True si l'utilisateur a cliqué sur « Annuler » (zenity terminé
        avec le code 1). Une fenêtre morte autrement est abandonnée."""
        if self._abandonnee:
            return False
        try:
            code = self._proc.poll()
        except Exception:
            self._abandonnee = True
            return False
        if code is None:
            return False  # fenêtre toujours ouverte
        if code == 1:
            return True  # clic sur « Annuler »
        self._abandonnee = True  # fermée autrement : on continue sans elle
        return False

    def fermer(self):
        """Ferme le stdin → la fenêtre se ferme ; réape le processus zenity.

        Borné par TIMEOUT_FERMETURE_ZENITY_SECONDES. Si zenity ignore l'EOF
        (revue, S13), on le tue PUIS on le réape avec un second wait() borné :
        sans ce wait() après kill(), le zenity tué resterait en état Z
        (zombie enfant du processus Nautilus). Toujours tentée, même si la
        fenêtre était déjà abandonnée, pour ne laisser aucun zombie.
        """
        self._abandonnee = True
        try:
            if self._proc.stdin is not None:
                self._proc.stdin.close()
        except Exception:
            pass
        try:
            self._proc.wait(timeout=TIMEOUT_FERMETURE_ZENITY_SECONDES)
        except subprocess.TimeoutExpired:
            # zenity ignore la fermeture de stdin : on le tue…
            try:
                self._proc.kill()
            except Exception:
                pass
            try:
                # …puis on le RÉAPE (wait borné) : sans lui, zombie garanti.
                self._proc.wait(timeout=TIMEOUT_FERMETURE_ZENITY_SECONDES)
            except subprocess.TimeoutExpired:
                # Même après SIGKILL le réap échoue (cas exotique, ex.
                # processus en état D) : abandonné — il sera réapté à la
                # sortie de Nautilus.
                pass
            except Exception:
                pass
        except Exception:
            pass


def _tuer_processus(proc):
    """Tue le processus any2md et le réape SANS attendre ses éventuels
    petits-enfants (qui héritent des pipes et retiendraient communicate()) :
    wait() sur le fils direct, puis fermeture des pipes. Défensif.

    Revue, S5 : le Popen d'any2md utilise start_new_session=True — le fils
    est chef de son propre groupe (pgid = pid) — donc on tue TOUT le groupe
    (os.killpg) : les petits-enfants (ex. un sleep lancé en arrière-plan par
    any2md) ne survivent pas à l'Annuler ou au timeout. Repli sur
    proc.kill() (fils direct seul) si killpg échoue (processus déjà mort,
    Popen sans start_new_session, factice de test sans pid réel…).
    """
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass
    for flux in (getattr(proc, "stdout", None), getattr(proc, "stderr", None)):
        try:
            if flux is not None:
                flux.close()
        except Exception:
            pass


def _tuer_processus_en_cours():
    """Tue ET réape le processus any2md suivi (suivi zombie), s'il y en a un.

    Appelé par le filet de _convertir_et_liberer AVANT toute notification :
    c'est lui qui garantit « aucun processus vivant, aucun zombie » quand une
    exception inattendue interrompt la conversion en plein communicate().
    """
    global _PROCESSUS_EN_COURS
    processus = _PROCESSUS_EN_COURS
    if processus is not None:
        _PROCESSUS_EN_COURS = None
        _tuer_processus(processus)


def _notifier_echecs(echecs):
    """Notification zenity RÉCAPITULATIVE des échecs, UNIQUEMENT si zenity
    est disponible. Sinon : rien (aucun blocage, aucune exception)."""
    if shutil.which("zenity") is None:
        return
    lignes = "\n".join(
        "• {} : {}".format(os.path.basename(chemin), detail)
        for chemin, detail in echecs
    )
    message = "Échec de conversion pour {} fichier(s) :\n{}".format(len(echecs), lignes)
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


def _notifier_annulation():
    """Notification « Conversion annulée » (zenity --warning), UNIQUEMENT si
    zenity est disponible. Sinon : rien (aucun blocage, aucune exception)."""
    if shutil.which("zenity") is None:
        return
    try:
        subprocess.run(
            [
                "zenity",
                "--warning",
                "--title=Any2MD",
                "--text=Conversion annulée.",
            ],
            check=False,
            capture_output=True,
            timeout=30,
        )
    except Exception:
        pass


def _notifier_erreur_inattendue():
    """Notification générique « Erreur inattendue pendant la conversion »
    (zenity --error), si zenity est disponible. Utilisée par le filet de
    sécurité du thread (revue, S7) et par le handler si le démarrage du
    thread échoue (revue, S8).

    Émise dans un thread daemon : zenity bloque jusqu'à ce que l'utilisateur
    ferme la boîte — JAMAIS dans le handler Nautilus. Entièrement défensive
    (y compris la création du thread). Sans zenity : rien.
    """
    if shutil.which("zenity") is None:
        return

    def _notifier():
        try:
            subprocess.run(
                [
                    "zenity",
                    "--error",
                    "--title=Any2MD",
                    "--text=Erreur inattendue pendant la conversion.",
                ],
                check=False,
                capture_output=True,
                timeout=30,
            )
        except Exception:
            pass

    try:
        threading.Thread(
            target=_notifier, name="any2md-notification", daemon=True
        ).start()
    except Exception:
        pass


def _notifier_deja_en_cours():
    """Notification « Conversion déjà en cours… » si zenity est disponible
    (activation refusée par le verrou anti-concurrence).

    Émise dans un thread daemon : zenity --info bloque jusqu'à ce que
    l'utilisateur ferme la boîte — JAMAIS dans le handler Nautilus, qui doit
    retourner immédiatement. Sans zenity : rien.
    """
    if shutil.which("zenity") is None:
        return

    def _notifier():
        try:
            subprocess.run(
                [
                    "zenity",
                    "--info",
                    "--title=Any2MD",
                    "--text=Conversion déjà en cours…",
                ],
                check=False,
                capture_output=True,
                timeout=30,
            )
        except Exception:
            pass

    try:
        # Revue S19 : start() peut lever (épuisement de ressources) — ne jamais
        # propager d'exception dans le handler Nautilus, comme _notifier_erreur_inattendue.
        threading.Thread(
            target=_notifier, name="any2md-notification", daemon=True
        ).start()
    except Exception:
        pass


def _convertir(chemins):
    """Convertit SÉQUENTIELLEMENT chaque chemin via la commande any2md.

    Exécuté dans un thread déporté (jamais dans le handler « activate »).
    Les arguments sont passés en LISTE (jamais shell=True, jamais
    d'eval/exec) : les noms de fichiers sont transmis intacts. Chaque appel
    est borné par TIMEOUT_CONVERSION_SECONDES (processus tué au-delà) et
    décodé avec errors="replace" (des octets non UTF-8 ne font pas avorter
    le lot).

    Lot 3c : une fenêtre zenity --progress --pulsate est pilotée par pipes
    pendant le lot (label « Conversion de « nom » (i/n) » par fichier,
    fermeture en fin de lot) ; le bouton Annuler (zenity terminé en code 1,
    surveillé par poll() entre les fichiers et pendant l'attente) tue le
    processus any2md en cours et arrête le lot. Si zenity est absent ou si
    le pilotage échoue, la conversion se déroule à l'identique, sans
    fenêtre. Les échecs sont collectés puis résumés dans une notification
    zenity si zenity est disponible ; en cas d'annulation, une notification
    « Conversion annulée » est émise à la place.
    """
    global _PROCESSUS_EN_COURS
    timeout = TIMEOUT_CONVERSION_SECONDES
    total = len(chemins)
    echecs = []
    annule = False
    fenetre = _FenetreProgression.ouvrir()
    try:
        for index, chemin in enumerate(chemins, start=1):
            if fenetre is not None:
                if fenetre.annulee():
                    annule = True
                    break
                fenetre.mettre_a_jour(
                    "Conversion de « {} » ({}/{})".format(
                        os.path.basename(chemin), index, total
                    )
                )
            try:
                proc = subprocess.Popen(
                    ["any2md", "--", chemin],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    errors="replace",
                    # Revue, S5 : nouvelle session → le fils est chef de son
                    # propre groupe (pgid = pid), ce qui permet à
                    # _tuer_processus de tuer TOUT le groupe (killpg) et pas
                    # seulement le fils direct (petits-enfants compris).
                    start_new_session=True,
                )
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                # OSError : any2md introuvable / lancement impossible.
                # SubprocessError : autres erreurs subprocess.
                # ValueError : couvre UnicodeDecodeError en défense.
                echecs.append((chemin, "erreur : {}".format(exc)))
                continue
            # Suivi zombie (revue) : on trace le processus en cours pour que
            # le filet de _convertir_et_liberer puisse le tuer ET le réaper
            # si une exception inattendue survient pendant l'attente.
            _PROCESSUS_EN_COURS = proc
            try:
                debut = time.monotonic()
                issue = "ok"
                sortie = ""
                erreur = ""
                # Limite DOCUMENTÉE (revue, S10 — pas de changement de
                # sémantique dans ce lot) : si any2md laisse un petit-enfant
                # vivant qui hérite de ses pipes stdout/stderr, communicate()
                # attend l'EOF de ces pipes Y COMPRIS après la mort du fils
                # direct → le fichier peut être marqué « timeout » à tort
                # (faux positif) au bout de TIMEOUT_CONVERSION_SECONDES, alors
                # que la conversion était finie. any2md ne lance pas de
                # processus persistant en pratique ; si cela arrivait, la
                # piste serait de lire les pipes dans un thread dédié ou de
                # passer par des fichiers temporaires.
                while True:
                    try:
                        # Sonde bornée : relance communicate() tant que le
                        # processus vit, en surveillant Annuler et le timeout.
                        # La sortie déjà lue n'est pas perdue entre deux sondes.
                        sortie, erreur = proc.communicate(
                            timeout=INTERVALLE_SURVEILLANCE_SECONDES
                        )
                        break
                    except subprocess.TimeoutExpired:
                        if fenetre is not None and fenetre.annulee():
                            # Clic sur « Annuler » : on tue any2md et on arrête
                            # le lot (les fichiers suivants ne sont pas convertis).
                            _tuer_processus(proc)
                            issue = "annule"
                            break
                        if time.monotonic() - debut >= timeout:
                            _tuer_processus(proc)
                            issue = "timeout"
                            break
                    except (OSError, subprocess.SubprocessError, ValueError) as exc:
                        # Mêmes cas qu'au lancement, survenus pendant l'attente.
                        _tuer_processus(proc)
                        echecs.append((chemin, "erreur : {}".format(exc)))
                        issue = "erreur"
                        break
                if issue == "annule":
                    annule = True
                    break
                if issue == "timeout":
                    echecs.append(
                        (
                            chemin,
                            "délai de {} s dépassé (processus tué)".format(timeout),
                        )
                    )
                    continue
                if issue == "erreur":
                    continue
                if proc.returncode != 0:
                    detail = (erreur or sortie or "").strip()
                    if not detail:
                        detail = "code retour {}".format(proc.returncode)
                    echecs.append((chemin, detail))
            finally:
                # On efface la trace UNIQUEMENT si le processus a été réapté
                # (communicate() ou _tuer_processus() ont fait wait() →
                # returncode renseigné). Si une exception INATTENDUE propage
                # d'ici, returncode est encore None : la trace RESTE, et le
                # filet de _convertir_et_liberer tuera et réapera le processus
                # (c'est exactement le chemin qui laissait un zombie).
                if proc.returncode is not None:
                    _PROCESSUS_EN_COURS = None
    finally:
        # Fin du lot (succès, échecs ou annulation) : fermer le stdin de
        # zenity ferme la fenêtre, AVANT la notification récapitulative.
        if fenetre is not None:
            fenetre.fermer()
    if annule:
        _notifier_annulation()
    elif echecs:
        _notifier_echecs(echecs)


def _convertir_et_liberer(chemins):
    """Enveloppe du thread de conversion : filet de sécurité (revue, S7 +
    suivi zombie) et relâchement du verrou anti-concurrence dans un
    « finally ».

    Filet : toute erreur INATTENDUE (hors des exceptions métier attrapées
    dans _convertir) tue ET réape d'ABORD le processus any2md éventuellement
    en cours (suivi _PROCESSUS_EN_COURS → _tuer_processus_en_cours, killpg +
    wait) — sans cela il resterait vivant ou deviendrait un zombie enfant de
    Nautilus — PUIS notifie (« Erreur inattendue… ») au lieu de passer
    silencieusement. Les BaseException (KeyboardInterrupt/SystemExit) subissent
    le même nettoyage puis sont laissées propager (ce ne sont pas des erreurs
    « métier » à avaler).
    """
    try:
        _convertir(chemins)
    except Exception:
        _tuer_processus_en_cours()
        _notifier_erreur_inattendue()
    except BaseException:
        _tuer_processus_en_cours()
        raise
    finally:
        _VERROU_CONVERSION.release()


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
            # Verrou anti-concurrence (Lot 3c), acquisition NON BLOQUANTE :
            # une activation pendant une conversion en cours (double-clic)
            # est REFUSÉE — pas de second lot — et retourne immédiatement.
            if not _VERROU_CONVERSION.acquire(blocking=False):
                _notifier_deja_en_cours()
                return
            # Travail DÉPORTÉ dans un thread daemon : le handler retourne
            # IMMÉDIATEMENT None, comme attendu par l'API Nautilus, pour ne
            # jamais geler l'UI. Les conversions restent séquentielles DANS
            # le thread et zenity (processus externe) est piloté depuis le
            # thread. Le verrou est relâché par le thread dans un « finally ».
            # daemon=True : si Nautilus quitte en cours de conversion, le
            # thread est interrompu (pas de blocage à la fermeture).
            try:
                thread = threading.Thread(
                    target=_convertir_et_liberer,
                    args=(chemins,),
                    name="any2md-conversion",
                    daemon=True,
                )
                thread.start()
            except Exception:
                # Revue, S8 : si la création/le démarrage du thread échoue,
                # on relâche le verrou (sinon TOUTES les conversions
                # suivantes seraient refusées) et on notifie sans propager
                # d'exception dans Nautilus.
                _VERROU_CONVERSION.release()
                _notifier_erreur_inattendue()
                return
            # Le thread reste interne à l'extension : ne pas le retourner
            # à Nautilus.
            return

        item.connect("activate", _on_activate)
        return [item]

    def get_background_items(self, *args):
        """Clic droit dans le VIDE (dossier courant) : AUCUN item — la
        conversion exige des fichiers sélectionnés. Implémenté explicitement
        car le stub d'interface Nautilus.MenuProvider lève TypeError s'il
        est invoqué sans surcharge (erreur journalisée par nautilus-python).
        Signature en *args pour la compat anciennes/nouvelles API."""
        return []
