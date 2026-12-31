"""Convertisseur de secours « maison » (Lot 2) — stdlib uniquement.

Dernier recours de la chaîne de responsabilité : can_handle() retourne True
pour TOUT format. Conversions maison pour TXT/MD (copie), CSV (table
Markdown), JSON (arborescence à puces) et HTML simple (via html.parser) ;
placeholder explicite pour tous les autres formats — écrit puis signalé par
une ConversionError(placeholder=True) pour éviter tout faux succès en CLI.

Ces conversions ne sont atteintes que si MarkItDown n'a pas géré le fichier
avant (ou a échoué), sauf TXT/MARKDOWN que MarkItDownConverter ne gère pas.

Limites connues du convertisseur HTML (« HTML simple », assumées) :
- les listes imbriquées sont aplaties (pas d'indentation par profondeur) ;
- <pre> est collapsé comme du texte courant (espaces condensés) ;
- <img> est ignoré (pas de ![alt](src)) ;
- un <strong>/<em> non fermé laisse son marqueur ouvert dans la sortie ;
- le contenu situé après un <script>/<style> jamais fermé n'est récupéré
  que si la fin du document contient du balisage ré-analysable (sinon il
  est perdu, car indistinguable du code script lui-même).
"""

import csv
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from any2md.converters.base import BaseConverter, ConversionError, aucun_texte
from any2md.detector import FileFormat, detect_format

_HEADING_TAGS = {f"h{level}": level for level in range(1, 7)}
_BLOCK_TAGS = frozenset({"p", "li", "ul", "ol", *_HEADING_TAGS})
_TAG_LIKE = re.compile(r"<\s*[a-zA-Z][^>]*>")

# Note (choix assumé, tranché par l'agent principal) : PAS de sanitisation
# HTML dans les cellules CSV ni dans les clés/valeurs JSON. Usage bureautique
# local : le Markdown produit peut légitimement contenir du HTML brut.


def _escape_cell(cell: str) -> str:
    """Échappe \\, | et les sauts de ligne pour une cellule de table Markdown.

    L'antislash est échappé AVANT le pipe : une cellule contenant déjà
    « \\| » doit produire « \\\\| » et non casser la table.
    """
    return (
        cell.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r\n", " ")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def _detect_delimiter(sample: str) -> str:
    """Détecte le délimiteur du CSV (',', ';' ou tabulation).

    csv.Sniffer d'abord ; s'il échoue (typiquement des lignes de longueurs
    inégales, qui rendent ses comptes incohérents), on compte les candidats
    sur la première ligne (l'en-tête) et on retient le plus fréquent,
    avec repli sur ',' (priorité à ',' en cas d'égalité).
    """
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        pass
    lines = sample.splitlines()
    header = lines[0] if lines else ""
    best = max((",", ";", "\t"), key=lambda d: header.count(d))
    return best if header.count(best) > 0 else ","


def _csv_to_markdown(input_path: Path) -> str:
    """Convertit un CSV en table Markdown (première ligne = en-têtes).

    Le délimiteur est détecté par _detect_delimiter (Sniffer puis repli sur
    l'en-tête). Les lignes sont normalisées à la largeur de l'en-tête
    (tronquées ou complétées avec des cellules vides) pour produire une
    table Markdown valide même si les lignes sont de longueurs inégales.
    """
    with input_path.open(newline="", encoding="utf-8") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        rows = [
            row
            for row in csv.reader(handle, delimiter=_detect_delimiter(sample))
            if row
        ]
    if not rows:
        raise ConversionError(
            input_path, FallbackConverter.name, "CSV vide ou illisible"
        )
    header, *body = rows
    width = len(header)

    def _row_line(row: list[str]) -> str:
        normalized = (row + [""] * width)[:width]
        return "| " + " | ".join(_escape_cell(cell) for cell in normalized) + " |"

    lines = [
        _row_line(header),
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend(_row_line(row) for row in body)
    return "\n".join(lines) + "\n"


def _scalar_to_str(value: Any) -> str:
    """Représente un scalaire JSON en texte lisible."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)


def _escape_key(key: str) -> str:
    """Échappe *, | et les sauts de ligne dans une clé (gras Markdown)."""
    return (
        str(key)
        .replace("\r\n", " ")
        .replace("\n", " ")
        .replace("\r", " ")
        .replace("*", "\\*")
        .replace("|", "\\|")
    )


def _render_json(value: Any, indent: int) -> list[str]:
    """Rend une valeur JSON en lignes Markdown (arborescence à puces)."""
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(value, dict):
        for key, sub in value.items():
            escaped_key = _escape_key(key)
            if isinstance(sub, (dict, list)):
                lines.append(f"{pad}- **{escaped_key}** :")
                lines.extend(_render_json(sub, indent + 1))
            else:
                lines.append(f"{pad}- **{escaped_key}** : {_scalar_to_str(sub)}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.extend(_render_json(item, indent + 1))
            else:
                lines.append(f"{pad}- {_scalar_to_str(item)}")
    else:
        lines.append(f"{pad}{_scalar_to_str(value)}")
    return lines


def _json_to_markdown(input_path: Path) -> str:
    """Convertit un JSON en arborescence Markdown."""
    with input_path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    return "\n".join(_render_json(data, 0)) + "\n"


class _MarkdownHTMLParser(HTMLParser):
    """Convertit un HTML simple en Markdown (titres, p, li, gras, liens...).

    Le contenu des balises script/style est entièrement ignoré.
    HTMLParser(convert_charrefs=True) décode les entités (&amp;, &lt;...).

    Robustesse au HTML malformé (aucune perte silencieuse de contenu) :
    - un <a> jamais fermé est « flushé » en texte brut, à la fermeture du
      bloc englobant ou en fin de flux ;
    - les marqueurs inline (** et *) ouverts dans un <a> sont routés dans
      le texte du lien (Markdown valide) ;
    - un <a> sans href n'active pas le mode lien (texte émis seul) ;
    - un <script>/<style> jamais fermé : HTMLParser (mode CDATA) livre alors
      tout le reste du document comme du texte brut ; si ce texte contient
      du balisage, il est ré-analysé en fin de flux pour récupérer le
      contenu qui suit.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._ending = "\n"  # les 2 derniers caractères émis (début = ligne vide)
        self._skip_depth = 0  # profondeur dans script/style
        self._link_href: str | None = None
        self._link_buf: list[str] = []
        self._pending_recovery: list[str] = []

    # -- utilitaires d'émission -------------------------------------------

    def _append(self, text: str) -> None:
        if not text:
            return
        self.parts.append(text)
        self._ending = (self._ending + text)[-2:]

    def _emit_inline(self, text: str) -> None:
        """Émet du inline : dans le tampon du lien si un lien est ouvert."""
        if self._link_href is not None:
            self._link_buf.append(text)
        else:
            self._append(text)

    def _flush_link(self) -> None:
        """Émet en texte brut le contenu d'un lien jamais fermé."""
        if self._link_href is not None:
            self._append("".join(self._link_buf))
            self._link_href = None
            self._link_buf = []

    def _newline(self) -> None:
        if not self._ending.endswith("\n"):
            self._append("\n")

    def _blank_line(self) -> None:
        if self._ending.endswith("\n\n"):
            return
        if self._ending.endswith("\n"):
            self._append("\n")
        else:
            self._append("\n\n")

    # -- callbacks HTMLParser ----------------------------------------------

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag in _BLOCK_TAGS:
            self._flush_link()
        if tag in _HEADING_TAGS:
            self._blank_line()
            self._append("#" * _HEADING_TAGS[tag] + " ")
        elif tag == "p":
            self._blank_line()
        elif tag == "li":
            self._newline()
            self._append("- ")
        elif tag in ("ul", "ol"):
            self._blank_line()
        elif tag in ("strong", "b"):
            self._emit_inline("**")
        elif tag in ("em", "i"):
            self._emit_inline("*")
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            if href:
                self._flush_link()  # <a> imbriqué : on clôt le précédent
                self._link_href = href
                self._link_buf = []
            # Sans href : pas de mode lien, le texte est émis seul.
        elif tag == "br":
            if self._link_href is not None:
                self._link_buf.append("\n")
            else:
                self._newline()

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag in _BLOCK_TAGS:
            self._flush_link()
        if tag in _HEADING_TAGS or tag == "p":
            self._blank_line()
        elif tag == "li":
            self._newline()
        elif tag in ("ul", "ol"):
            self._blank_line()
        elif tag in ("strong", "b"):
            self._emit_inline("**")
        elif tag in ("em", "i"):
            self._emit_inline("*")
        elif tag == "a" and self._link_href is not None:
            text = "".join(self._link_buf).strip()
            self._append(f"[{text}]({self._link_href})")
            self._link_href = None
            self._link_buf = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            # Dans un script/style, HTMLParser (mode CDATA) livre du texte
            # brut. Si la balise n'est jamais refermée, tout le reste du
            # document arrive ici : on le met de côté pour une récupération
            # en fin de flux s'il contient du balisage.
            if _TAG_LIKE.search(data):
                self._pending_recovery.append(data)
            return
        collapsed = re.sub(r"\s+", " ", data)
        if self._link_href is not None:
            self._link_buf.append(collapsed)
            return
        if not collapsed.strip():
            # Espace pure : conservée au milieu d'une ligne, ignorée en début
            # de ligne (évite des lignes ne contenant que des espaces).
            if not self._ending.endswith("\n"):
                self._append(" ")
            return
        self._append(collapsed)

    # -- fin de flux --------------------------------------------------------

    def _recover_unclosed_script(self) -> None:
        """Récupère le contenu situé après un script/style jamais fermé.

        Le texte brut mis de côté est ré-analysé à partir de la première
        balise qu'il contient (le code script qui précède est abandonné).
        """
        if self._skip_depth <= 0 or not self._pending_recovery:
            return
        for chunk in self._pending_recovery:
            match = _TAG_LIKE.search(chunk)
            if match is None:
                continue
            sub = _MarkdownHTMLParser()
            sub.feed(chunk[match.start() :])
            sub.close()
            recovered = sub.get_markdown()
            if recovered:
                self._blank_line()
                self._append(recovered)
        self._pending_recovery = []
        self._skip_depth = 0

    def get_markdown(self) -> str:
        """Assemble les morceaux, traite les cas malformés, normalise."""
        self._recover_unclosed_script()
        self._flush_link()
        text = "".join(self.parts)
        lines = [line.rstrip() for line in text.splitlines()]
        out: list[str] = []
        for line in lines:
            if line == "" and (not out or out[-1] == ""):
                continue
            out.append(line)
        while out and out[-1] == "":
            out.pop()
        if not out:
            return ""
        return "\n".join(out) + "\n"


def _html_to_markdown(input_path: Path) -> str:
    """Convertit un HTML simple en Markdown via html.parser (stdlib)."""
    parser = _MarkdownHTMLParser()
    parser.feed(input_path.read_text(encoding="utf-8"))
    parser.close()
    return parser.get_markdown()


def _placeholder(input_path: Path, file_format: FileFormat) -> str:
    """Placeholder explicite pour les formats non convertissables."""
    name = input_path.name
    return (
        f"# {name}\n"
        "\n"
        f"> Conversion non disponible pour ce format ({file_format.value}).\n"
        f"> Fichier source : `{name}`\n"
    )


class FallbackConverter(BaseConverter):
    """Conversions maison stdlib + placeholder — dernier recours, gère tout."""

    name = "fallback"

    def can_handle(self, file_format: FileFormat) -> bool:
        """Toujours True : c'est le dernier recours de la chaîne."""
        return True

    def convert(self, input_path: Path, output_path: Path) -> str:
        """Dispatche selon le format détecté et écrit le résultat en UTF-8.

        Formats non convertissables, ou conversion sans texte : le placeholder
        est ÉCRIT dans output_path PUIS une ConversionError(placeholder=True)
        est levée —
        le fichier existe mais aucune conversion n'a eu lieu. La CLI en
        déduit le code 3 (conversion non disponible) au lieu d'un faux
        « Conversion réussie ».
        """
        file_format = detect_format(input_path)
        copie = file_format in (FileFormat.TEXT, FileFormat.MARKDOWN)
        content: str | None = None
        try:
            if copie:
                content = input_path.read_text(encoding="utf-8")
            elif file_format is FileFormat.CSV:
                content = _csv_to_markdown(input_path)
            elif file_format is FileFormat.JSON:
                content = _json_to_markdown(input_path)
            elif file_format is FileFormat.HTML:
                content = _html_to_markdown(input_path)
            # Une copie est fidèle, même faite d'espaces ; une conversion sans
            # texte ne vaut pas mieux qu'un format non convertissable.
            if content is None or (not copie and aucun_texte(input_path, content)):
                output_path.write_text(
                    _placeholder(input_path, file_format), encoding="utf-8"
                )
                raise ConversionError(
                    input_path,
                    self.name,
                    f"conversion non disponible pour ce format ({file_format.value})",
                    placeholder=True,
                )
            output_path.write_text(content, encoding="utf-8")
        except ConversionError:
            raise
        except Exception as exc:
            raise ConversionError(input_path, self.name, str(exc)) from exc
        return str(output_path)
