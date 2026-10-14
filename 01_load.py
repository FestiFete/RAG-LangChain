"""Étape 1 — Charger un PDF et découvrir l'objet `Document` de LangChain."""

from langchain_core.documents import Document
from pypdf import PdfReader

PDF_PATH = "data/constitution.pdf"


def load_pdf(path: str) -> list[Document]:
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


if __name__ == "__main__":
    docs = load_pdf(PDF_PATH)
    print(f"Nombre de Documents : {len(docs)}\n")

    # Un Document n'a que deux attributs :
    #   - page_content : le texte brut
    #   - metadata     : un dictionnaire d'informations sur la source (fichier, page...)
    first = docs[0]
    print("=== metadata du 1er Document ===")
    print(first.metadata)
    print("\n=== page_content du 1er Document (500 premiers caractères) ===")
    print(first.page_content[:500])

    print("\n=== Taille de chaque page (en caractères) ===")
    for doc in docs:
        print(f"page {doc.metadata['page']:>2} : {len(doc.page_content):>5} caractères")
