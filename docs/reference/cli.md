<!-- Généré par tools/generer_reference.py : ne pas modifier à la main. -->

# Ligne de commande

| Argument | Effet |
|---|---|
| `-h`, `--help` | Affiche l'aide. |
| `file` | Fichier source à convertir. |
| `-o`, `--output` | Fichier de sortie Markdown (défaut : &lt;source>.md). |
| `-f`, `--force` | Écrase le fichier de sortie s'il existe déjà. |
| `--version` | Affiche la version. |

## Codes de retour

| Code | Sens |
|---|---|
| `0` | succès (conversion effectuée) |
| `1` | erreur de conversion ou de choix du fichier de sortie |
| `2` | arguments invalides (argparse) |
| `3` | conversion non disponible pour ce format : aucun convertisseur n'a pu convertir le fichier ; un fichier placeholder a été créé (jamais de faux « Conversion réussie » dans ce cas) |
| `5` | fichier d'entrée introuvable |
