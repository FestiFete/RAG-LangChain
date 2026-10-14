"""Étape 2 — Découper les pages en chunks avec RecursiveCharacterTextSplitter."""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from loader import load_pdf

CHUNK_SIZE = 1000  # taille maximale d'un chunk, en caractères
CHUNK_OVERLAP = 150  # caractères partagés entre deux chunks voisins

if __name__ == "__main__":
    pages = load_pdf()

    # Le splitter essaie de couper sur les séparateurs dans cet ordre :
    #   "\n\n" (paragraphe) → "\n" (ligne) → " " (mot) → "" (caractère)
    # Il ne descend au séparateur suivant que si le morceau reste trop gros.
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        add_start_index=True,  # ajoute la position du chunk dans sa page aux metadata
    )
    chunks = splitter.split_documents(pages)

    print(f"{len(pages)} pages → {len(chunks)} chunks\n")

    sizes = [len(c.page_content) for c in chunks]
    print(f"Taille des chunks : min {min(sizes)}, moyenne {sum(sizes) // len(sizes)}, max {max(sizes)}\n")

    # Les metadata de la page sont copiées dans chaque chunk : c'est ce qui permettra de citer la source.
    sample = chunks[30]
    print("=== Un chunk au hasard (n°30) ===")
    print(f"metadata : {sample.metadata}")
    print(sample.page_content)

    # Le chevauchement : la fin d'un chunk se retrouve au début du suivant (s'ils sont sur la même page).
    a, b = chunks[30], chunks[31]
    print("\n=== Chevauchement entre les chunks 30 et 31 ===")
    print(f"... fin du chunk 30   : {a.page_content[-150:]!r}")
    print(f"début du chunk 31 ... : {b.page_content[:150]!r}")
