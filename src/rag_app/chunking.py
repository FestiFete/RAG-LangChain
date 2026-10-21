"""Découpage structurel : un chunk par article, alinéas numérotés (ADR-0018).

Trois étapes séparées, pour pouvoir tester la logique sans PDF :
    extract_paragraphs(pdf)    PDF → paragraphes (page, texte)        ← dépend de pymupdf4llm
    merge_page_breaks(...)     recolle les paragraphes coupés par un changement de page
    chunk_paragraphs(...)      structure texte → titre → article → alinéas  ← logique pure
"""

import re

from langchain_core.documents import Document

MAX_CHARS = 2000  # au-delà, l'article est découpé entre deux alinéas, en répétant son en-tête
CONSTITUTION = "Constitution de 1958"

ANNEXES = {  # début d'un texte annexe → nom du texte
    "CHARTE DE L'ENVIRONNEMENT": "Charte de l'environnement de 2004",
    "PREAMBULE DE LA CONSTITUTION DU 27 OCTOBRE 1946": "Préambule de la Constitution de 1946",
    "DECLARATION DES DROITS": "Déclaration des droits de l'homme et du citoyen de 1789",
}
ARTICLE = re.compile(r"^ARTICLE\s+(PREMIER|\d+(?:\s*-\s*\d+)?)\s*(?:er)?\s*\.?\s*(.*)$", re.DOTALL)
TITRE = re.compile(r"^Titre\s+([IVXL]+(?:\s+BIS)?|premier)$", re.IGNORECASE)
ROMAN = re.compile(r"^[IVX]+$")  # articles de la Déclaration de 1789

Paragraph = tuple[int, str]  # (numéro de page, texte)


# --- 1. Extraction et nettoyage ----------------------------------------------------------------------
def clean(paragraph: str) -> str:
    text = re.sub(r"</?sup>|[*_#]", "", paragraph)  # balises Markdown : gras, italique, titres, exposants
    text = " ".join(text.split())
    if re.fullmatch(r"(?:[A-ZÉÈ] )+[A-ZÉÈ]", text):  # titres espacés : « P R É A M B U L E »
        text = text.replace(" ", "")
    return text


def is_footer(text: str) -> bool:
    return text == "8 mars 2024" or text.isdigit()  # date et numéro de page


def extract_paragraphs(pdf_path: str) -> list[Paragraph]:
    import pymupdf4llm  # import local : inutile à l'exécution de l'agent (seulement à l'ingestion)

    paragraphs: list[Paragraph] = []
    for page in pymupdf4llm.to_markdown(pdf_path, page_chunks=True):
        number = page["metadata"]["page_number"]
        for raw in page["text"].split("\n\n"):
            text = clean(raw)
            if text and not is_footer(text):
                paragraphs.append((number, text))
    return merge_page_breaks(paragraphs)


def merge_page_breaks(paragraphs: list[Paragraph]) -> list[Paragraph]:
    """Recolle un paragraphe coupé par un changement de page : le précédent ne finit pas par une
    ponctuation finale et le suivant commence par une minuscule."""
    merged: list[Paragraph] = []
    for page, text in paragraphs:
        if merged and not re.search(r"[.;:!?»)]$", merged[-1][1]) and text[:1].islower():
            merged[-1] = (merged[-1][0], f"{merged[-1][1]} {text}")
        else:
            merged.append((page, text))
    return merged


# --- 2. Structure : texte → titre → article → alinéas ----------------------------------------------
def build_chunks(texte: str, titre: str | None, article: str, alineas: list[Paragraph], source: str) -> list[Document]:
    """Un article → un ou plusieurs chunks ; chaque alinéa est préfixé [alinéa N]."""
    label = article if article in ("En-tête", "Préambule") else f"ARTICLE {article}"
    header = " — ".join(part for part in (texte, titre, label) if part)
    numbered = [(page, f"[alinéa {i}] {text}") for i, (page, text) in enumerate(alineas, start=1)]

    groups: list[list[Paragraph]] = []
    current: list[Paragraph] = []
    for item in numbered:  # groupes de MAX_CHARS au plus ; un alinéa n'est jamais coupé
        if current and sum(len(t) for _, t in current) + len(item[1]) > MAX_CHARS:
            groups.append(current)
            current = []
        current.append(item)
    if current:
        groups.append(current)

    chunks = []
    first = 1
    for g, group in enumerate(groups):
        last = first + len(group) - 1
        pages = sorted({page for page, _ in group})
        chunks.append(Document(
            page_content=header + (" (suite)" if g > 0 else "") + "\n" + "\n".join(t for _, t in group),
            metadata={
                "source": source, "texte": texte, "titre": titre or "", "article": article,
                "page": pages[0], "pages": "-".join(map(str, sorted({pages[0], pages[-1]}))),
                "alineas": f"{first}-{last}" if last > first else str(first),
            },
        ))
        first = last + 1
    return chunks


def chunk_paragraphs(paragraphs: list[Paragraph], source: str = "") -> list[Document]:
    """Machine à états qui parcourt les paragraphes et produit un chunk par article."""
    texte, titre, article = CONSTITUTION, None, "En-tête"
    alineas: list[Paragraph] = []
    chunks: list[Document] = []
    expecting_titre_name = False

    def flush() -> None:
        if alineas:
            chunks.extend(build_chunks(texte, titre, article, alineas, source))
            alineas.clear()

    for page, text in paragraphs:
        annexe = next((name for start, name in ANNEXES.items() if text.upper().startswith(start)), None)
        if annexe:  # début d'un texte annexe
            flush()
            texte, titre, article = annexe, None, "Préambule"
        elif text.upper() == "PRÉAMBULE":
            flush()
            article = "Préambule"
        elif match := TITRE.match(text):
            flush()
            titre, expecting_titre_name = f"Titre {match.group(1)}", True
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


def load_articles(pdf_path: str) -> list[Document]:
    return chunk_paragraphs(extract_paragraphs(pdf_path), source=pdf_path)
