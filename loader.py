"""Chargement du corpus : un Document LangChain par page du PDF."""

from langchain_core.documents import Document
from pypdf import PdfReader

PDF_PATH = "data/constitution.pdf"


def load_pdf(path: str = PDF_PATH) -> list[Document]:
    """Mini-loader : un Document LangChain par page du PDF.

    C'est exactement ce que font les "loaders" de LangChain : lire une source
    et la convertir en liste de Document (texte + métadonnées).
    """
    reader = PdfReader(path)
    return [
        Document(
            page_content=page.extract_text(),
            metadata={"source": path, "page": i + 1},  # pages numérotées à partir de 1
        )
        for i, page in enumerate(reader.pages)
    ]
