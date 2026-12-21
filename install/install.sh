#!/usr/bin/env bash
# Installateur Linux d'Any2MD (Lot 3 — intégration Nautilus).
#
# Installe uniquement dans le HOME de l'utilisateur (aucun chemin en dur,
# aucun sudo) :
#   - $HOME/.local/share/any2md/                        package + venv Python
#   - $HOME/.local/bin/any2md                           lanceur (lien symbolique)
#   - $HOME/.local/share/nautilus/scripts/Convertir-en-MD
#
# Usage :
#   ./install.sh             installation (idempotente, ré-exécutable)
#   ./install.sh --uninstall désinstallation
#
# Comportement destructif ASSUMÉ et documenté (pas de manifeste à ce stade) :
#   - à la réinstallation, le contenu de ~/.local/share/any2md (package et
#     venv) est REMPLACÉ, ainsi que le script Nautilus : les modifications
#     manuelles dans ces emplacements sont perdues (avertissement affiché) ;
#   - --uninstall supprime TOUT le répertoire ~/.local/share/any2md, y
#     compris d'éventuels fichiers ajoutés manuellement, plus le lanceur et
#     le script Nautilus (avertissement affiché). Une confirmation interactive
#     n'est demandée QUE si stdin est un TTY ; sinon (script, CI, tests) la
#     suppression procède directement pour rester scriptable.
#   - le lanceur ~/.local/bin/any2md n'est JAMAIS écrasé s'il existe et
#     n'est pas le lien symbolique créé par Any2MD (refus + exit 1).
#
# Sécurité : HOME doit être absolu (vérifié avant canonicalisation), puis
# est canonicalisé (realpath -m) et refusé s'il résout vers « / » (couvre
# « /. », « /// », etc.). Toutes les suppressions (rm -rf) portent sur des
# chemins LITTÉRAUX dérivés de ce HOME canonicalisé : rm -rf ne suit pas un
# symlink en DERNIER composant, la cible d'un tel lien est donc préservée.
# Limite assumée : un répertoire INTERMÉDIAIRE symlinké (ex. « .local/share »
# lui-même lien) est traversé par rm -rf — impact négligeable en pratique
# sur une machine personnelle.
#
# Variable d'environnement ANY2MD_SKIP_PIP=1 : saute l'étape venv/pip
# (réservée aux tests automatisés) ; le reste (copies, lanceur, script
# Nautilus) est identique.

set -euo pipefail

# ---------------------------------------------------------------------------
# HOME canonicalisé — tout dérive de HOME_CANON (aucun chemin en dur)
# ---------------------------------------------------------------------------

log() {
    printf '%s\n' "$*"
}

erreur() {
    printf 'Erreur : %s\n' "$*" >&2
}

avertissement() {
    printf 'AVERTISSEMENT : %s\n' "$*" >&2
}

HOME_BRUT="${HOME:-}"
if [ -z "$HOME_BRUT" ]; then
    erreur "\$HOME est vide ou non défini. Abandon par sécurité."
    exit 1
fi

# HOME doit être un chemin ABSOLU littéral : realpath -m résoudrait sinon
# un chemin relatif contre le répertoire courant.
case "$HOME_BRUT" in
    /*) ;;
    *)
        erreur "HOME invalide (« $HOME_BRUT ») : chemin absolu requis. Abandon par sécurité."
        exit 1
        ;;
esac

# realpath -m canonicalise (résout « /. », « /// », « .. », les symlinks).
HOME_CANON="$(realpath -m "$HOME_BRUT")"
if [ -z "$HOME_CANON" ] || [ "$HOME_CANON" = "/" ]; then
    erreur "HOME invalide (« $HOME_BRUT » → « $HOME_CANON ») : différent de / requis. Abandon par sécurité."
    exit 1
fi

INSTALL_DIR="$HOME_CANON/.local/share/any2md"
BIN_DIR="$HOME_CANON/.local/bin"
SCRIPT_DIR="$HOME_CANON/.local/share/nautilus/scripts"
NAUTILUS_NOM="Convertir-en-MD"

# Répertoire contenant ce script (install/), puis racine du projet.
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJET_DIR="$(dirname "$SOURCE_DIR")"

# ---------------------------------------------------------------------------
# Détection OS et prérequis
# ---------------------------------------------------------------------------

detecte_os() {
    case "$(uname -s)" in
        Linux) printf 'linux\n' ;;
        Darwin) printf 'macos\n' ;;
        *) printf 'autre\n' ;;
    esac
}

verifie_python() {
    if ! command -v python3 >/dev/null 2>&1; then
        erreur "python3 est introuvable dans le PATH. Installez Python 3.10+ puis relancez."
        exit 1
    fi
    if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
        erreur "Python 3.10 ou supérieur est requis (détecté : $(python3 --version 2>&1))."
        exit 1
    fi
}

# ---------------------------------------------------------------------------
# Installation
# ---------------------------------------------------------------------------

installe() {
    local lanceur="$BIN_DIR/any2md"
    local cible_lanceur="$INSTALL_DIR/venv/bin/any2md"

    # Refus d'écraser un lanceur préexistant qui n'est pas le nôtre : on ne
    # touche pas au fichier, l'utilisateur le supprimera manuellement.
    if [ -e "$lanceur" ] || [ -L "$lanceur" ]; then
        if [ -L "$lanceur" ] && [ "$(readlink "$lanceur")" = "$cible_lanceur" ]; then
            : # lien créé par Any2MD : on le recrée à l'identique
        else
            erreur "le lanceur « $lanceur » existe déjà et n'est pas le lien symbolique créé par Any2MD. Refus de l'écraser : supprimez-le manuellement puis relancez."
            exit 1
        fi
    fi

    # Avertissement de réinstallation : le comportement est destructif.
    if [ -e "$INSTALL_DIR" ] || [ -L "$INSTALL_DIR" ]; then
        avertissement "Réinstallation : le contenu de $INSTALL_DIR (package et venv) sera remplacé, ainsi que le script Nautilus. Les modifications manuelles dans ces emplacements seront perdues."
    fi

    log "Installation d'Any2MD…"

    log "→ Copie du package et des métadonnées dans $INSTALL_DIR…"
    mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$SCRIPT_DIR"
    # Chemin LITTÉRAL : rm -rf ne suit pas un symlink en dernier composant,
    # la cible d'un éventuel lien « any2md » est préservée.
    rm -rf -- "$INSTALL_DIR/any2md"
    cp -r "$PROJET_DIR/any2md" "$INSTALL_DIR/any2md"
    # Les caches Python du poste de build n'ont pas à être installés.
    find "$INSTALL_DIR/any2md" -type d -name __pycache__ -exec rm -rf -- {} +
    cp "$PROJET_DIR/pyproject.toml" "$INSTALL_DIR/pyproject.toml"
    # README.md est référencé par pyproject.toml (champ readme) : requis par pip.
    cp "$PROJET_DIR/README.md" "$INSTALL_DIR/README.md"

    if [ "${ANY2MD_SKIP_PIP:-0}" = "1" ]; then
        log "→ ANY2MD_SKIP_PIP=1 : création du venv et pip install sautés (réservé aux tests automatisés)."
    else
        # Purge de l'ancien venv AVANT recréation : les dépendances obsolètes
        # ne persistent plus. Le chemin est validé via sa version résolue
        # (realpath -m : non vide, absolu, différent de /) mais la suppression
        # porte sur le chemin LITTÉRAL — rm -rf ne suit pas un symlink en
        # dernier composant, la cible d'un venv-lier est préservée.
        local venv_resolu
        venv_resolu="$(realpath -m "$INSTALL_DIR/venv")"
        if [ -z "$venv_resolu" ] || [ "${venv_resolu#/}" = "$venv_resolu" ] || [ "$venv_resolu" = "/" ]; then
            erreur "chemin de venv invalide (« $venv_resolu »). Abandon par sécurité."
            exit 1
        fi
        log "→ Purge de l'ancien environnement virtuel…"
        rm -rf -- "$INSTALL_DIR/venv"
        log "→ Création de l'environnement virtuel…"
        python3 -m venv "$INSTALL_DIR/venv"
        log "→ Installation du package et de ses dépendances (pip)…"
        "$INSTALL_DIR/venv/bin/pip" install --quiet "$INSTALL_DIR"
    fi

    log "→ Création du lanceur $lanceur…"
    ln -sf "$cible_lanceur" "$lanceur"

    log "→ Installation du script Nautilus dans $SCRIPT_DIR…"
    cp "$SOURCE_DIR/nautilus/$NAUTILUS_NOM" "$SCRIPT_DIR/$NAUTILUS_NOM"
    chmod +x "$SCRIPT_DIR/$NAUTILUS_NOM"

    log ""
    log "Installation terminée !"
    log "  Programme       : $INSTALL_DIR"
    log "  Lanceur         : $lanceur"
    log "  Script Nautilus : $SCRIPT_DIR/$NAUTILUS_NOM"
    log ""
    log "Redémarrez Nautilus (nautilus -q) pour voir l'option dans le menu Scripts."
}

# ---------------------------------------------------------------------------
# Désinstallation
# ---------------------------------------------------------------------------

desinstalle() {
    # Garde de cohérence : INSTALL_DIR dérive de HOME_CANON (validé en
    # amont : absolu, différent de /). On vérifie que le chemin résolu
    # n'est ni vide ni « / » (cas INSTALL_DIR lien vers « / »). La
    # suppression porte sur le chemin LITTÉRAL : rm -rf ne suit pas un
    # symlink en dernier composant — seul le lien est supprimé, sa cible
    # est préservée.
    local install_resolu
    install_resolu="$(realpath -m "$INSTALL_DIR")"
    if [ -z "$install_resolu" ] || [ "$install_resolu" = "/" ]; then
        erreur "chemin d'installation inattendu (« $INSTALL_DIR » → « $install_resolu »). Abandon par sécurité."
        exit 1
    fi

    avertissement "Suppression de tout le répertoire $INSTALL_DIR, y compris d'éventuels fichiers ajoutés manuellement."

    # Confirmation interactive UNIQUEMENT si stdin est un TTY ; sinon
    # (script, CI, tests) on procède directement pour rester scriptable.
    if [ -t 0 ]; then
        printf 'Confirmer la suppression ? [o/N] ' >&2
        local reponse=""
        IFS= read -r reponse || true
        case "$reponse" in
            o | O | oui | Oui | OUI) ;;
            *)
                log "Abandon : aucune suppression effectuée."
                exit 0
                ;;
        esac
    fi

    log "Désinstallation d'Any2MD…"

    if [ -e "$INSTALL_DIR" ] || [ -L "$INSTALL_DIR" ]; then
        log "→ Suppression de $INSTALL_DIR…"
        # Chemin LITTÉRAL : rm -rf ne suit pas un symlink en dernier
        # composant — seul le lien est supprimé, sa cible est préservée.
        rm -rf -- "$INSTALL_DIR"
    fi
    if [ -e "$BIN_DIR/any2md" ] || [ -L "$BIN_DIR/any2md" ]; then
        log "→ Suppression du lanceur $BIN_DIR/any2md…"
        rm -f -- "$BIN_DIR/any2md"
    fi
    if [ -e "$SCRIPT_DIR/$NAUTILUS_NOM" ]; then
        log "→ Suppression du script Nautilus $SCRIPT_DIR/$NAUTILUS_NOM…"
        rm -f -- "$SCRIPT_DIR/$NAUTILUS_NOM"
    fi

    log "Désinstallation terminée."
    log "Redémarrez Nautilus (nautilus -q) pour que le menu Scripts soit mis à jour."
}

# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

main() {
    case "$(detecte_os)" in
        linux) ;;
        macos)
            erreur "macOS sera pris en charge au Lot 5. En attendant, utilisez Any2MD en ligne de commande."
            exit 1
            ;;
        *)
            erreur "système d'exploitation non supporté : $(uname -s)."
            exit 1
            ;;
    esac

    case "${1:-}" in
        "")
            verifie_python
            installe
            ;;
        --uninstall)
            desinstalle
            ;;
        *)
            erreur "option inconnue : $1 (usage : install.sh [--uninstall])"
            exit 1
            ;;
    esac
}

main "$@"
