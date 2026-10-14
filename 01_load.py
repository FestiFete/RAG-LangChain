"""Étape 1 — Charger un PDF et découvrir l'objet `Document` de LangChain."""

from loader import load_pdf

if __name__ == "__main__":
    docs = load_pdf()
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
