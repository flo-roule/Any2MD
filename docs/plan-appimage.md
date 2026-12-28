# Plan : livrer Any2MD en AppImage

État : proposé le 28 décembre 2026, à valider avant tout code.

## Objectif

Un seul fichier `Any2MD-X.Y.Z-x86_64.AppImage`, qui convertit sans sudo, sans Python à installer ni téléchargement, et peut
ajouter puis retirer le clic droit « Convertir en MD ».

## Situation actuelle

- [install.sh](../install/install.sh) copie le programme, crée un environnement Python et télécharge les dépendances.
- L'extension [any2md.py](../install/nautilus-python/any2md.py) lance la commande `any2md` trouvée dans le `PATH`.
- `markitdown[all]` 0.1.10 et ses dépendances, mesurés le 28 décembre 2026 : 265 Mo sur le disque avant compression, dont
  pandas 48 Mo, onnxruntime 45 Mo et speech_recognition 38 Mo. glibc la plus récente exigée : 2.34, donc compatible avec
  Ubuntu 24.04. Mesure faite avec Python 3.14 ; à refaire avec la version livrée.

## Point à trancher : l'audio part chez Google

Le [README](../README.md) annonce « 100 % local ». Or la transcription audio de MarkItDown appelle `recognize_google`, qui
envoie le son au service vocal de Google. C'est vrai dès aujourd'hui, sans AppImage. Lu dans le code de MarkItDown 0.1.10, non
essayé avec un vrai fichier.

## Risques

1. **Taille et démarrage** : Python et les bibliothèques sont chargés à chaque fichier converti par le clic droit.
2. **Dépendances non figées** : `>=0.1,<0.2` peut donner deux images différentes pour le même code.
3. **AppImage déplacée** : le clic droit viserait un fichier absent.

## Choix à valider

| Choix | Options | Recommandation |
|---|---|---|
| Contenu | **A.** Python et bibliothèques inclus. **B.** Python du système | **A** : les bibliothèques ne sont pas dans les paquets d'Ubuntu |
| Python livré | **A.** python-build-standalone, version figée. **B.** Celui d'Ubuntu, copié | **A** : prévu pour être déplacé |
| Dépendances | **A.** Seulement celles des documents (Word, PowerPoint, Excel, PDF, courriels Outlook). **B.** `[all]` | **A** : retire l'audio envoyé à Google, Azure et YouTube |
| Audio | **A.** Annoncé non pris en charge. **B.** Gardé, avec accord explicite avant tout envoi | **A** : tient la promesse « 100 % local » |
| Plancher | **A.** Ubuntu 24.04. **B.** Ubuntu 26.04 | **A** : Python est inclus, et Nautilus y est assez récent pour le clic droit |

## Lot 1 : dépendances figées et promesse tenue (moyen)

Fichiers : `pyproject.toml`, fichier de verrou, `any2md/detector.py`, `any2md/converters/`, README, `docs/utilisateur.md`.

- [ ] Versions et empreintes figées dans un fichier de verrou.
- [ ] Un fichier audio donne le code 3 (« conversion non disponible ») et un message clair.
- [ ] Les conversions de documents marchent réseau coupé.
- [ ] La liste des formats annoncés correspond à ce qui est réellement converti, format par format.

## Lot 2 : construire le fichier (moyen)

Fichiers : `tools/construire-appimage.sh`, `livraison/` (AppRun, `.desktop`, icône), `.gitignore`.

- [ ] Construction dans un conteneur Ubuntu 24.04.
- [ ] Python, appimagetool 1.9.1 et type2-runtime 20251108 : empreintes SHA-256 contrôlées, arrêt si elles diffèrent.
- [ ] La construction échoue si un binaire exige une glibc plus récente que celle d'Ubuntu 24.04.
- [ ] Le Python livré ignore `PYTHONPATH`, `PYTHONHOME` et les paquets de l'utilisateur.
- [ ] `--version` donne la version et le commit ; les codes de retour sont inchangés.
- [ ] Licences d'Any2MD et des bibliothèques incluses. Le dépôt annonce MIT mais n'a pas de fichier `LICENSE` : à ajouter.
- [ ] Taille finale et durée d'une conversion d'un petit fichier mesurées et notées ici.

## Lot 3 : clic droit réversible (moyen)

- [ ] `any2md --integrer` pose l'extension avec le chemin de `$APPIMAGE` ; `--retirer` enlève exactement ce qui a été posé.
- [ ] Un fichier qui ne vient pas d'Any2MD n'est jamais écrasé.
- [ ] AppImage déplacée : chemin corrigé en relançant `--integrer`. Absente : message clair, Fichiers ne plante pas.
- [ ] `python3-nautilus` ou `zenity` absent : signalé, avec la commande d'installation.
- [ ] Une installation faite par `install.sh` est reprise sans laisser deux entrées dans le menu.

## Lot 4 : vérifier et documenter (petit)

- [ ] Ubuntu 24.04 et 26.04 vierges : conversion d'un DOCX, d'un XLSX, d'un PPTX et d'un PDF, avec et sans FUSE, réseau coupé.
- [ ] Essai à la main du clic droit, de la progression et du bouton Annuler.
- [ ] README et guide à jour : installation, plancher, retrait. Réglages de build du projet à jour dans Baguette.

## Validation

`python -m pytest tests/` vert à chaque lot, tests écrits d'abord pour les lots 1 et 3.

## Hors périmètre

Windows, macOS et Pandoc ([plan d'implémentation](plan-implementation.md), lots 4 à 6), mise à jour automatique, processeurs
ARM, publication.
