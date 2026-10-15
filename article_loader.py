"""Piste 1.1 — Découpage STRUCTUREL : un chunk par article, alinéas numérotés.

Au lieu de couper tous les 1000 caractères (02_split.py), on suit la structure du document :
  texte (Constitution, Charte, Préambule de 1946, Déclaration de 1789) → titre → article → alinéas.

pymupdf4llm convertit le PDF en Markdown en conservant les paragraphes (= les alinéas),
contrairement à pypdf qui coupe chaque ligne.

Usage :
    uv run python article_loader.py            # statistiques + aperçu de l'article 49
    uv run python article_loader.py 34         # aperçu d'un autre article
"""

import re
import sys

import pymupdf4llm
from langchain_core.documents import Document

from config import PDF_PATH

MAX_CHARS = 2000  # au-delà, l'article est découpé par groupes d'alinéas (en répétant son en-tête)

ANNEXES = {  # début d'un texte annexe → nom du texte
    "CHARTE DE L'ENVIRONNEMENT": "Charte de l'environnement de 2004",
    "PREAMBULE DE LA CONSTITUTION DU 27 OCTOBRE 1946": "Préambule de la Constitution de 1946",
    "DECLARATION DES DROITS": "Déclaration des droits de l'homme et du citoyen de 1789",
}
ARTICLE = re.compile(r"^ARTICLE\s+(PREMIER|\d+(?:\s*-\s*\d+)?)\s*(?:er)?\s*\.?\s*(.*)$", re.DOTALL)
TITRE = re.compile(r"^Titre\s+([IVXL]+(?:\s+BIS)?|premier)$", re.IGNORECASE)
ROMAN = re.compile(r"^[IVX]+$")  # articles de la Déclaration de 1789


# --- 1. Extraire des paragraphes propres, avec leur page --------------------------------------------
def clean(paragraph: str) -> str:
    text = re.sub(r"</?sup>|[*_#]", "", paragraph)  # balises Markdown : gras, italique, titres, exposants
    text = " ".join(text.split())
    if re.fullmatch(r"(?:[A-ZÉÈ] )+[A-ZÉÈ]", text):  # titres espacés : « P R É A M B U L E »
        text = text.replace(" ", "")
    return text


def is_footer(text: str) -> bool:
    return text == "8 mars 2024" or text.isdigit()  # date et numéro de page


def load_paragraphs(path: str) -> list[tuple[int, str]]:
    paragraphs: list[tuple[int, str]] = []
    for page in pymupdf4llm.to_markdown(path, page_chunks=True):
        number = page["metadata"]["page_number"]
        for raw in page["text"].split("\n\n"):
            text = clean(raw)
            if not text or is_footer(text):
                continue
            # Un paragraphe coupé par un changement de page : le précédent ne finit pas par une ponctuation
            # finale et celui-ci commence par une minuscule → on les recolle.
            if paragraphs and not re.search(r"[.;:!?»)]$", paragraphs[-1][1]) and text[0].islower():
                paragraphs[-1] = (paragraphs[-1][0], f"{paragraphs[-1][1]} {text}")
            else:
                paragraphs.append((number, text))
    return paragraphs


# --- 2. Parcourir la structure et produire un chunk par article --------------------------------------
def build_chunks(texte: str, titre: str | None, article: str, alineas: list[tuple[int, str]]) -> list[Document]:
    """Un article → un ou plusieurs chunks ; chaque alinéa est préfixé [alinéa N]."""
    label = article if article in ("En-tête", "Préambule") else f"ARTICLE {article}"
    header = " — ".join(part for part in (texte, titre, label) if part)
    numbered = [(page, f"[alinéa {i}] {text}") for i, (page, text) in enumerate(alineas, start=1)]

    groups, current = [], []
    for item in numbered:  # groupes d'alinéas de MAX_CHARS au plus (un alinéa n'est jamais coupé)
        if current and sum(len(t) for _, t in current) + len(item[1]) > MAX_CHARS:
            groups.append(current)
            current = []
        current.append(item)
    if current:
        groups.append(current)

    chunks = []
    for g, group in enumerate(groups):
        first = numbered.index(group[0]) + 1
        last = first + len(group) - 1
        title = header + (" (suite)" if g > 0 else "")  # l'en-tête est répété : aucun morceau sans son titre
        pages = sorted({page for page, _ in group})
        chunks.append(Document(
            page_content=title + "\n" + "\n".join(text for _, text in group),
            metadata={
                "source": PDF_PATH, "texte": texte, "titre": titre or "", "article": article,
                "page": pages[0], "pages": "-".join(map(str, sorted({pages[0], pages[-1]}))),
                "alineas": f"{first}-{last}" if last > first else str(first),
            },
        ))
    return chunks


def load_articles(path: str = PDF_PATH) -> list[Document]:
    texte, titre, article = "Constitution de 1958", None, "En-tête"
    alineas: list[tuple[int, str]] = []
    chunks: list[Document] = []
    expecting_titre_name = False

    def flush():
        if alineas:
            chunks.extend(build_chunks(texte, titre, article, alineas))
            alineas.clear()

    for page, text in load_paragraphs(path):
        annexe = next((name for start, name in ANNEXES.items() if text.upper().startswith(start)), None)
        if annexe:  # début d'un texte annexe
            flush()
            texte, titre, article = annexe, None, "Préambule"
        elif text.upper() == "PRÉAMBULE":
            flush()
            article = "Préambule"
        elif TITRE.match(text):
            flush()
            titre, expecting_titre_name = f"Titre {TITRE.match(text).group(1)}", True
        elif expecting_titre_name:  # le paragraphe qui suit « Titre II » est son nom
            titre, expecting_titre_name = f"{titre} : {text.capitalize()}", False
        elif match := ARTICLE.match(text):
            flush()
            article = "1" if match.group(1) == "PREMIER" else match.group(1).replace(" ", "")
            if match.group(2).strip():  # le début de l'article est sur la même ligne que son titre
                alineas.append((page, match.group(2).strip()))
        elif ROMAN.match(text) and texte.startswith("Déclaration"):
            flush()
            article = text
        else:
            alineas.append((page, text))
    flush()
    return chunks


if __name__ == "__main__":
    chunks = load_articles()
    sizes = [len(c.page_content) for c in chunks]
    print(f"{len(chunks)} chunks — taille : min {min(sizes)}, moyenne {sum(sizes) // len(sizes)}, max {max(sizes)}")
    by_text = {}
    for c in chunks:
        by_text[c.metadata["texte"]] = by_text.get(c.metadata["texte"], 0) + 1
    print("par texte :", by_text)

    wanted = sys.argv[1] if len(sys.argv) > 1 else "49"
    for c in chunks:
        if c.metadata["article"] == wanted and c.metadata["texte"] == "Constitution de 1958":
            print(f"\n=== metadata : {c.metadata}\n{c.page_content}")
