"""Piste 1.2 — Recherche HYBRIDE : mots-clés (BM25) + sens (embeddings), fusionnés par RRF.

- Les embeddings comprennent le SENS (« avortement » ≈ « interruption volontaire de grossesse »)
  mais gèrent mal les identifiants exacts (« 49 », « alinéa 3 »).
- BM25 fait l'inverse : il retrouve les MOTS exacts, sans comprendre le sens.
- La fusion RRF (Reciprocal Rank Fusion) combine les deux classements.

Usage :
    uv run python hybrid_search.py                        # questions de démonstration
    uv run python hybrid_search.py "ma question"
"""

import re
import sys
import unicodedata

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from rank_bm25 import BM25Okapi

from config import CHROMA_DIR, COLLECTION_ARTICLES, EMBEDDING_MODEL

RRF_K = 60  # constante classique de la formule RRF : atténue l'écart entre les tout premiers rangs
CANDIDATES = 20  # nombre de résultats demandés à chaque recherche avant la fusion

# Mots trop fréquents pour aider à distinguer deux chunks (« mots vides »)
STOPWORDS = set("""
le la les l un une des de du d et ou à au aux en dans par pour sur avec sans que qui quoi quel quelle quels
quelles est sont être il elle ils elles ce cet cette ces se sa son ses leur leurs ne pas plus peut peuvent
comment combien pourquoi y a t
""".split())

vector_store = Chroma(
    collection_name=COLLECTION_ARTICLES,
    embedding_function=OllamaEmbeddings(model=EMBEDDING_MODEL),
    persist_directory=CHROMA_DIR,
)


# --- 1. BM25 : un index de mots-clés, construit en mémoire à partir des chunks de Chroma ---------------
def tokenize(text: str) -> list[str]:
    """Minuscules, sans accents, découpage en mots, sans les mots vides. « Alinéa 3 » → ['alinea', '3']."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return [word for word in re.findall(r"\w+", text) if word not in STOPWORDS]


_data = vector_store.get(include=["documents", "metadatas"])
CHUNKS = [Document(page_content=t, metadata=m) for t, m in zip(_data["documents"], _data["metadatas"], strict=True)]
bm25 = BM25Okapi([tokenize(chunk.page_content) for chunk in CHUNKS])


def bm25_search(query: str, k: int = CANDIDATES) -> list[Document]:
    scores = bm25.get_scores(tokenize(query))
    best = sorted(range(len(CHUNKS)), key=lambda i: scores[i], reverse=True)[:k]
    return [CHUNKS[i] for i in best if scores[i] > 0]


def semantic_search(query: str, k: int = CANDIDATES) -> list[Document]:
    return vector_store.similarity_search(query, k=k)


# --- 2. RRF : fusionner des classements en ne regardant que les RANGS -----------------------------------
def rrf_fusion(rankings: list[list[Document]], k: int) -> list[Document]:
    """score(chunk) = somme sur chaque classement de 1 / (RRF_K + rang).

    On ne compare pas les scores bruts (un score BM25 et une similarité cosinus n'ont pas la même échelle) :
    seuls les rangs comptent. Un chunk bien classé par les DEUX recherches l'emporte.
    """
    scores: dict[str, float] = {}
    by_key: dict[str, Document] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            key = doc.page_content  # identifie un chunk de façon unique
            scores[key] = scores.get(key, 0) + 1 / (RRF_K + rank)
            by_key[key] = doc
    best = sorted(scores, key=scores.get, reverse=True)[:k]
    return [by_key[key] for key in best]


def hybrid_search(query: str, k: int = 4) -> list[Document]:
    return rrf_fusion([semantic_search(query), bm25_search(query)], k)


def label(doc: Document) -> str:
    return f"art. {doc.metadata['article']}" + (" (Charte)" if doc.metadata["texte"].startswith("Charte") else "")


if __name__ == "__main__":
    for question in sys.argv[1:] or [
        "Que permet l'article 49 alinéa 3 ?",
        "Que dit le 49.3 ?",
        "La Constitution protège-t-elle l'accès à l'avortement ?",
        "Qui autorise la déclaration de guerre ?",
    ]:
        print(f"\nQuestion : {question}   (mots-clés : {tokenize(question)})")
        for name, results in [
            ("sémantique", semantic_search(question, 4)),
            ("BM25      ", bm25_search(question, 4)),
            ("hybride   ", hybrid_search(question, 4)),
        ]:
            print(f"  {name} → {[label(d) for d in results]}")
