"""Étape 4 — Rechercher dans la base Chroma (sans LLM) : ce que le retriever ramène vraiment."""

import sys

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

from config import CHROMA_DIR, COLLECTION_NAME, EMBEDDING_MODEL, K

# On ROUVRE la base existante : aucun chunk n'est re-vectorisé, seule la question le sera.
vector_store = Chroma(
    collection_name=COLLECTION_NAME,
    embedding_function=OllamaEmbeddings(model=EMBEDDING_MODEL),
    persist_directory=CHROMA_DIR,
)

QUESTIONS = [
    "Qui autorise la déclaration de guerre ?",
    "Combien de temps dure le mandat du chef de l'État ?",
    "Le droit à l'avortement est-il dans la Constitution ?",
]

if __name__ == "__main__":
    questions = sys.argv[1:] or QUESTIONS  # on peut passer sa propre question en argument
    for question in questions:
        print(f"\n{'=' * 100}\nQuestion : {question}\n")
        # Renvoie des couples (Document, distance). Distance cosinus = 1 - similarité : PLUS PETIT = PLUS PROCHE.
        results = vector_store.similarity_search_with_score(question, k=K)
        for rank, (doc, distance) in enumerate(results, start=1):
            preview = " ".join(doc.page_content.split())[:160]  # texte sur une ligne, tronqué
            print(f"  #{rank}  page {doc.metadata['page']:>2}  similarité {1 - distance:.3f}  | {preview}...")
