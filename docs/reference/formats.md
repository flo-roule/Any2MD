<!-- Généré par tools/generer_reference.py : ne pas modifier à la main. -->

# Formats reconnus

MarkItDown est essayé d'abord, puis la conversion de secours. Si aucune n'aboutit :

- format sans conversion de secours : Any2MD écrit un fichier d'attente et rend le code 3 ;
- format avec conversion de secours : rien n'est écrit, code 1 ;
- fichier non vide dont aucun texte n'est tiré : fichier d'attente, code 3.

« Confié à MarkItDown » dit ce que tente le code, pas la qualité du résultat : voir les
[limites connues](../utilisateur.md#limites-connues).

| Format | Extensions | Confié à MarkItDown | Conversion de secours |
|---|---|---|---|
| docx | `.docx` | oui | non |
| doc | `.doc` | oui | non |
| odt | `.odt` | oui | non |
| pptx | `.pptx` | oui | non |
| xlsx | `.xlsx` | oui | non |
| pdf | `.pdf` | oui | non |
| rtf | `.rtf` | oui | non |
| html | `.html`, `.htm` | oui | oui |
| epub | `.epub` | oui | non |
| latex | `.tex` | non | non |
| rst | `.rst` | non | non |
| asciidoc | `.adoc` | non | non |
| org | `.org` | non | non |
| csv | `.csv` | oui | oui |
| json | `.json` | oui | non |
| xml | `.xml` | oui | non |
| text | `.txt` | non | oui |
| markdown | `.md`, `.markdown` | non | oui |
| image | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp` | oui | non |
| audio | `.mp3`, `.wav`, `.m4a`, `.flac` | oui | non |
