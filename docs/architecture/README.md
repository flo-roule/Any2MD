# Architecture

Any2MD est une commande Python qui convertit un fichier en Markdown, et une extension Nautilus qui la lance depuis le
menu contextuel. Seul Linux est pris en charge pour le menu ; la suite prévue est dans le
[plan](../plan-implementation.md).

## Quels blocs, et qui appelle qui ?

La commande ne connaît pas Nautilus : l'extension la lance comme n'importe quel programme.

```mermaid
flowchart LR
  accTitle: Blocs d'Any2MD et programmes externes
  accDescr: L'extension Nautilus lance la commande any2md, qui détecte le format puis essaie MarkItDown et la conversion de secours. La transcription audio de MarkItDown appelle Google.
  personne([Utilisateur]) -->|clic droit| extension[Extension Nautilus]
  personne -->|terminal| cli[Commande any2md]
  extension -->|lance| cli
  extension -.->|affiche l'avancement| zenity[[zenity, facultatif]]
  cli -->|demande le format| detecteur[Détecteur]
  cli -->|essaie d'abord| markitdown[MarkItDownConverter]
  cli -->|essaie ensuite| secours[FallbackConverter]
  markitdown -->|appelle| lib[[Bibliothèque markitdown]]
  lib -.->|audio seulement| google[[Google Speech]]
```

Sources : [extension](../../install/nautilus-python/any2md.py), [commande](../../any2md/cli.py),
[détecteur](../../any2md/detector.py), [MarkItDown](../../any2md/converters/markitdown_conv.py),
[secours](../../any2md/converters/fallback.py). L'appel à Google est dans la dépendance `markitdown`, pas dans ce dépôt.

| Bloc | Rôle | Où |
|---|---|---|
| Commande | vérifie les chemins, enchaîne les convertisseurs, choisit le code de retour | [cli.py](../../any2md/cli.py) |
| Détecteur | déduit le format de la dernière extension, sans lire le contenu | [detector.py](../../any2md/detector.py) |
| Convertisseurs | un par moteur, même contrat `BaseConverter` | [converters/](../../any2md/converters/) |
| Extension | menu, fenêtre d'avancement, annulation | [any2md.py](../../install/nautilus-python/any2md.py) |
| Installateur | copie dans le dossier personnel, sans `sudo` | [install.sh](../../install/install.sh) |

## Que se passe-t-il quand on convertit un fichier ?

Chaque convertisseur capable est essayé jusqu'au premier succès. Un format sans conversion donne un fichier d'attente et
le code 3, jamais une fausse réussite.

```mermaid
sequenceDiagram
  accTitle: Conversion d'un fichier
  accDescr: La commande refuse les chemins invalides, essaie MarkItDown puis la conversion de secours, et distingue succès, fichier d'attente et erreur par son code de retour.
  actor U as Appelant
  participant C as Commande
  participant M as MarkItDownConverter
  participant S as FallbackConverter
  U->>C: any2md fichier
  opt source absente, sortie existante ou identique
    C-->>U: refus, code 5 ou 1, rien d'écrit
  end
  opt format confié à MarkItDown
    C->>M: convertit
    M-->>C: succès ou ConversionError
  end
  opt pas encore converti
    C->>S: convertit
    S-->>C: succès, fichier d'attente ou erreur
  end
  C-->>U: code 0, 3 ou 1
```

Sources : [commande](../../any2md/cli.py), [chaîne](../../any2md/converters/__init__.py),
[contrat](../../any2md/converters/base.py). Liste complète des codes : [référence](../reference/cli.md#codes-de-retour).

## Que se passe-t-il depuis le menu de Nautilus ?

Le travail se fait dans un fil à part, pour ne jamais figer Nautilus, et un seul lot tourne à la fois.

```mermaid
sequenceDiagram
  accTitle: Conversion depuis Nautilus
  accDescr: L'extension démarre un fil, ouvre une fenêtre zenity, convertit les fichiers un par un, et s'arrête si l'utilisateur annule ou si un fichier dépasse le délai.
  participant N as Nautilus
  participant F as Fil de conversion
  participant Z as zenity
  participant A as any2md
  N->>F: démarre, si aucun lot en cours
  F->>Z: ouvre la fenêtre
  loop chaque fichier
    F->>A: lance le programme
    alt terminé
      A-->>F: code de retour
    else plus de 300 s
      F->>A: tue, note l'échec, passe au suivant
    else Annuler
      Z-->>F: fermeture avec le code 1
      F->>A: tue, arrête le lot
    end
  end
  F->>Z: ferme, puis résume les échecs
```

Sources : [extension](../../install/nautilus-python/any2md.py)

À savoir avant d'y toucher :

- Les chemins sont passés en liste d'arguments après `--`, jamais par un shell.
- zenity est facultatif : absent ou en panne, la conversion continue sans fenêtre.
- `any2md` a son propre groupe de processus, pour que l'annulation tue aussi ses enfants.
- L'extension demande Nautilus 43 ou plus (API 4.x).
- Un processus enfant qui garderait la sortie ouverte ferait croire à un délai dépassé ; `any2md` n'en laisse pas.

## Où modifier quoi ?

| Pour… | Commencer par |
|---|---|
| reconnaître une extension | `EXTENSION_MAP` dans [detector.py](../../any2md/detector.py) |
| ajouter un moteur | une classe `BaseConverter`, puis `_converters` dans [\_\_init\_\_.py](../../any2md/converters/__init__.py), avant le secours qui accepte tout |
| changer une option ou un code | [cli.py](../../any2md/cli.py), codes décrits en tête du fichier |
| changer le menu | [any2md.py](../../install/nautilus-python/any2md.py) |
