"""Génération d'un PDF minimal valide pour les tests (aucun binaire commité).

Le PDF produit contient une page avec une ligne de texte extractible, ce qui
permet de vérifier les conversions PDF via markitdown (extra [pdf] / [all]).
"""

from pathlib import Path


def _echapper_pdf(texte: str) -> str:
    """Échappe les caractères spéciaux des chaînes PDF."""
    return texte.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def ecrire_pdf(chemin: Path, texte: str = "Bonjour PDF Any2MD") -> Path:
    """Écrit un PDF minimal valide contenant ``texte`` et retourne ``chemin``."""
    stream = f"BT /F1 24 Tf 100 700 Td ({_echapper_pdf(texte)}) Tj ET"
    objs = [
        "<</Type/Catalog/Pages 2 0 R>>",
        "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        (
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
            "/Resources<</Font<</F1 5 0 R>>>>>>"
        ),
        f"<</Length {len(stream)}>>stream\n{stream}\nendstream",
        "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]

    out = "%PDF-1.4\n"
    offsets: list[int] = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{i} 0 obj\n{body}\nendobj\n"
    xref_pos = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n"
    out += (
        f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\n" f"startxref\n{xref_pos}\n%%EOF"
    )
    chemin.write_bytes(out.encode("latin-1"))
    return chemin
