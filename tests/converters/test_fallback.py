"""Tests de any2md/converters/fallback.py (Lot 2).

FallbackConverter : conversions maison stdlib (TXT/MD, CSV, JSON, HTML)
et placeholder explicite pour les autres formats — écrit puis signalé par
une ConversionError(placeholder=True). can_handle() True pour tout.
"""

import shutil
from pathlib import Path

import pytest

from any2md.converters.base import ConversionError
from any2md.converters.fallback import FallbackConverter
from any2md.detector import FileFormat

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.fixture
def converter() -> FallbackConverter:
    return FallbackConverter()


def _copy(fixture_name: str, tmp_path: Path) -> Path:
    """Copie une fixture dans tmp_path et retourne le chemin de la copie."""
    dest = tmp_path / fixture_name
    shutil.copyfile(FIXTURES / fixture_name, dest)
    return dest


class TestCanHandle:
    def test_name(self, converter: FallbackConverter) -> None:
        assert converter.name == "fallback"

    def test_handles_every_format(self, converter: FallbackConverter) -> None:
        """Dernier recours : can_handle True pour TOUS les formats."""
        for fmt in FileFormat:
            assert converter.can_handle(fmt) is True


class TestTextAndMarkdown:
    """Critère 2.1 : TXT/MD -> copie du contenu tel quel."""

    def test_txt_copy_identical(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = _copy("sample.txt", tmp_path)
        output = tmp_path / "sample.md"
        result = converter.convert(source, output)
        assert result == str(output)
        assert output.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")

    def test_markdown_copy_identical(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "note.md"
        content = "# Titre\n\nDéjà du **Markdown** valide.\n"
        source.write_text(content, encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        assert output.read_text(encoding="utf-8") == content

    def test_missing_source_raises_conversion_error(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(tmp_path / "absent.txt", tmp_path / "out.md")
        assert excinfo.value.converter_name == "fallback"
        assert excinfo.value.input_path == tmp_path / "absent.txt"


class TestCsv:
    """Critère 2.4 : CSV -> table Markdown, | échappés."""

    def test_csv_to_markdown_table(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = _copy("sample.csv", tmp_path)
        output = tmp_path / "sample.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        lines = content.splitlines()
        # En-têtes
        assert lines[0] == "| nom | description | prix |"
        # Ligne séparatrice
        assert lines[1] == "| --- | --- | --- |"
        # Lignes de données
        assert "| Pommes | FRUIT \\| frais | 2.50 |" in lines
        assert "| Poires | Fruit de saison | 3.00 |" in lines
        assert '| Scoubidous | une cellule "avec guillemets" | 1.00 |' in lines

    def test_csv_pipe_escaped_and_newlines_replaced(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "pipes.csv"
        source.write_text('a,b\n"x|y","ligne1\nligne2"\n', encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "x\\|y" in content
        assert "ligne1 ligne2" in content
        assert "ligne1\nligne2" not in content

    def test_empty_csv_raises_conversion_error(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "vide.csv"
        source.touch()
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, tmp_path / "out.md")
        assert excinfo.value.converter_name == "fallback"

    def test_undecodable_csv_raises_conversion_error(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "binaire.csv"
        source.write_bytes(b"\xff\xfe\x00\x01 invalide utf-8")
        with pytest.raises(ConversionError):
            converter.convert(source, tmp_path / "out.md")


class TestJson:
    """Critère 2.5 : JSON -> arborescence Markdown à puces, clés en gras."""

    def test_json_to_markdown_tree(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = _copy("sample.json", tmp_path)
        output = tmp_path / "sample.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        # Clés scalaires en gras
        assert "- **projet** : Any2MD" in content
        assert "- **version** : 0.1.0" in content
        assert "- **stable** : true" in content
        assert "- **licence** : null" in content
        # Clé dont la valeur est un conteneur : deux-points puis sous-bloc indenté
        assert "- **auteurs** :" in content
        assert "- **metadata** :" in content
        # Sous-bloc indenté de 2 espaces
        assert "  - **nom** : Alice" in content
        assert "  - **role** : design" in content
        assert "  - **downloads** : 42" in content
        # Listes à puces
        assert "    - cli" in content
        assert "    - markdown" in content
        assert "    - conversion" in content

    def test_json_root_scalar(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "scalar.json"
        source.write_text("42", encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        assert output.read_text(encoding="utf-8").strip() == "42"

    def test_json_false_scalar(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "false.json"
        source.write_text('{"actif": false}', encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        assert "- **actif** : false" in output.read_text(encoding="utf-8")

    def test_json_root_list(self, converter: FallbackConverter, tmp_path: Path) -> None:
        source = tmp_path / "liste.json"
        source.write_text('["a", "b", 3]', encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "- a" in content
        assert "- b" in content
        assert "- 3" in content

    def test_invalid_json_raises_conversion_error(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "casse.json"
        source.write_text("{ pas du json", encoding="utf-8")
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, tmp_path / "out.md")
        assert excinfo.value.converter_name == "fallback"
        assert excinfo.value.input_path == source


class TestHtml:
    """Critère 2.6 : HTML simple -> Markdown (titres, listes, liens, script ignoré)."""

    def test_html_to_markdown(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = _copy("sample.html", tmp_path)
        output = tmp_path / "sample.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        # Titres
        assert "# Titre principal" in content
        # Paragraphe avec gras et italique
        assert "Un paragraphe avec du **gras** et du *italique*." in content
        # Liste à puces
        assert "- Premier élément" in content
        assert "- Deuxième élément" in content
        # Lien [texte](href)
        assert "[Example](https://example.com)" in content
        # sauts de ligne <br>
        assert "À bientôt." in content
        # script et style entièrement ignorés
        assert "ignore-moi" not in content
        assert "alert" not in content
        assert ".secret" not in content
        assert "<script" not in content
        assert "<style" not in content

    def test_html_heading_levels(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "niveaux.html"
        source.write_text(
            "<h1>Un</h1><h2>Deux</h2><h3>Trois</h3>"
            "<h4>Quatre</h4><h5>Cinq</h5><h6>Six</h6>",
            encoding="utf-8",
        )
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        for level, word in enumerate(
            ["Un", "Deux", "Trois", "Quatre", "Cinq", "Six"], start=1
        ):
            assert f"{'#' * level} {word}" in content

    def test_html_entities_decoded(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "entites.html"
        source.write_text("<p>Fish &amp; Chips &lt;3</p>", encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "Fish & Chips <3" in content
        assert "&amp;" not in content

    def test_html_inline_space_preserved(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Une espace entre deux balises inline doit être conservée."""
        source = tmp_path / "inline.html"
        source.write_text("<p><strong>a</strong> <em>b</em></p>", encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        assert "**a** *b*" in output.read_text(encoding="utf-8")

    def test_html_empty_document(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "vide.html"
        source.touch()
        output = tmp_path / "out.md"
        converter.convert(source, output)
        assert output.read_text(encoding="utf-8") == ""


class TestPlaceholder:
    """Formats non convertissables : placeholder ÉCRIT puis ConversionError
    leveragee avec placeholder=True (la CLI en déduit le code 3, jamais un
    faux « Conversion réussie »)."""

    def test_unknown_format_placeholder(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "document.xyz"
        source.write_text("peu importe", encoding="utf-8")
        output = tmp_path / "out.md"
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, output)
        assert excinfo.value.placeholder is True
        assert excinfo.value.converter_name == "fallback"
        # Le placeholder est bien écrit AVANT de lever l'erreur.
        content = output.read_text(encoding="utf-8")
        assert content.startswith("# document.xyz")
        assert "unknown" in content
        assert "`document.xyz`" in content
        assert "Conversion non disponible" in content

    def test_known_but_unsupported_format_placeholder(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Un .pdf factice : format détecté 'pdf', non convertible maison."""
        source = tmp_path / "doc.pdf"
        source.write_bytes(b"%PDF-1.4 factice")
        output = tmp_path / "out.md"
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, output)
        assert excinfo.value.placeholder is True
        content = output.read_text(encoding="utf-8")
        assert "# doc.pdf" in content
        assert "(pdf)" in content

    def test_placeholder_exact_format(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "image.png"
        source.write_bytes(b"\x89PNG factice")
        output = tmp_path / "out.md"
        with pytest.raises(ConversionError) as excinfo:
            converter.convert(source, output)
        assert excinfo.value.placeholder is True
        assert output.read_text(encoding="utf-8") == (
            "# image.png\n"
            "\n"
            "> Conversion non disponible pour ce format (image).\n"
            "> Fichier source : `image.png`\n"
        )


class TestCsvRobustness:
    """Bugs #7 et #8 : échappement antislash et tables de largeur inégale."""

    def test_csv_backslash_escaped_before_pipe(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #7 : une cellule contenant déjà `\\` avant `|` ne casse pas la table."""
        source = tmp_path / "antislash.csv"
        # Cellule brute : a\|b (un antislash puis un pipe)
        source.write_text('col\n"a\\|b"\n', encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        # Attendu : antislash doublé PUIS pipe échappé -> « a » + 3 antislashs + « |b »
        assert "a" + "\\" * 3 + "|b" in content

    def test_csv_uneven_rows_normalized(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #8 : lignes plus courtes/longues que l'en-tête -> table valide."""
        source = tmp_path / "inegal.csv"
        source.write_text("a,b,c\n1,2\n1,2,3,4,5\n", encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        lines = output.read_text(encoding="utf-8").splitlines()
        assert lines[0] == "| a | b | c |"
        assert lines[1] == "| --- | --- | --- |"
        assert lines[2] == "| 1 | 2 |  |"  # ligne courte complétée avec du vide
        assert lines[3] == "| 1 | 2 | 3 |"  # ligne longue tronquée
        for line in lines:
            assert line.count("|") == 4  # même nombre de colonnes partout

    def test_csv_semicolon_delimiter(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #8 : délimiteur ';' détecté par csv.Sniffer."""
        source = tmp_path / "pointvirgule.csv"
        source.write_text("nom;prix\nPommes;2.50\nPoires;3.00\n", encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "| nom | prix |" in content
        assert "| --- | --- |" in content
        assert "| Pommes | 2.50 |" in content
        assert "| Poires | 3.00 |" in content

    def test_csv_semicolon_with_uneven_rows(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #8 (cas combiné) : ';' ET lignes inégales -> ';' détecté quand même.

        csv.Sniffer échoue sur des lignes de longueurs inégales : la détection
        doit replier sur le comptage des délimiteurs de l'en-tête.
        """
        source = tmp_path / "mixte.csv"
        source.write_text(
            "nom;prix;stock\nPommes;2.50\nPoires;3.00;12;extra\n", encoding="utf-8"
        )
        output = tmp_path / "out.md"
        converter.convert(source, output)
        lines = output.read_text(encoding="utf-8").splitlines()
        assert lines[0] == "| nom | prix | stock |"
        assert lines[1] == "| --- | --- | --- |"
        assert lines[2] == "| Pommes | 2.50 |  |"  # complétée
        assert lines[3] == "| Poires | 3.00 | 12 |"  # tronquée


class TestJsonKeyEscaping:
    """Bug #9 : les clés contenant *, | ou un saut de ligne ne cassent pas le MD."""

    def test_json_keys_escaped(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        source = tmp_path / "cles.json"
        source.write_text('{"a**b": 1, "x|y": 2, "l\\nk": 3}', encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "- **a\\*\\*b** : 1" in content
        assert "- **x\\|y** : 2" in content
        assert "- **l k** : 3" in content  # saut de ligne remplacé par une espace


class TestHtmlRobustness:
    """Bugs #1 à #4 : du HTML malformé ne doit pas perdre de contenu silencieusement."""

    def test_unclosed_link_keeps_following_content(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #1 : <a> non fermé -> le texte accumulé est émis brut, la suite est gardée."""
        source = tmp_path / "lien_ouvert.html"
        source.write_text(
            '<p>Avant <a href="http://x">lien</p><p>APRES</p>', encoding="utf-8"
        )
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "Avant" in content
        assert "APRES" in content

    def test_unclosed_link_at_eof_flushes_raw_text(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #1 (variante) : <a> non fermé jusqu'à la fin du flux."""
        source = tmp_path / "lien_eof.html"
        source.write_text('<p>Avant <a href="http://x">lien', encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "Avant" in content
        assert "lien" in content

    def test_inline_markers_inside_link(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #2 : <strong> dans <a> -> marqueurs dans le texte du lien."""
        source = tmp_path / "gras_lien.html"
        source.write_text(
            '<a href="http://x"><strong>gras</strong></a>', encoding="utf-8"
        )
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "[**gras**](http://x)" in content
        assert "****" not in content

    def test_link_without_href_emits_text_only(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #3 : <a> sans href -> texte seul, pas de [texte]()."""
        source = tmp_path / "sans_href.html"
        source.write_text("<p>Voir <a>ce lien</a> ici</p>", encoding="utf-8")
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "Voir ce lien ici" in content
        assert "](" not in content

    def test_unclosed_script_keeps_following_content(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Bug #4 : <script> non fermé -> le contenu qui suit n'est pas perdu."""
        source = tmp_path / "script_ouvert.html"
        source.write_text(
            "<p>Avant</p><script>var x = 1;\n<p>APRES</p>\n", encoding="utf-8"
        )
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "Avant" in content
        assert "APRES" in content

    def test_closed_script_still_ignored(
        self, converter: FallbackConverter, tmp_path: Path
    ) -> None:
        """Non-régression : un script bien fermé reste entièrement ignoré."""
        source = tmp_path / "script_ferme.html"
        source.write_text(
            "<p>Avant</p><script>var x = 1;</script><p>APRES</p>", encoding="utf-8"
        )
        output = tmp_path / "out.md"
        converter.convert(source, output)
        content = output.read_text(encoding="utf-8")
        assert "Avant" in content
        assert "APRES" in content
        assert "var x" not in content
