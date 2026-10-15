"""Piste 1.1 — Comparer les deux découpages sur la RECHERCHE seule (sans LLM, rapide).

Pour chaque question factuelle : rang du premier chunk qui couvre une page attendue.

Usage :
    uv run python compare_chunking.py
"""

import json

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

from config import CHROMA_DIR, COLLECTION_ARTICLES, COLLECTION_NAME, EMBEDDING_MODEL

K = 4
embeddings = OllamaEmbeddings(model=EMBEDDING_MODEL)
stores = {
    "1000 caractères": Chroma(collection_name=COLLECTION_NAME, embedding_function=embeddings, persist_directory=CHROMA_DIR),
    "par article": Chroma(collection_name=COLLECTION_ARTICLES, embedding_function=embeddings, persist_directory=CHROMA_DIR),
}


def covered_pages(doc) -> set[int]:
    """Pages couvertes par un chunk : « pages » = "16-17" pour un chunk structurel, sinon « page »."""
    bounds = [int(p) for p in str(doc.metadata.get("pages", doc.metadata["page"])).split("-")]
    return set(range(bounds[0], bounds[-1] + 1))


if __name__ == "__main__":
    questions = [q for q in json.load(open("eval_questions.json", encoding="utf-8")) if q["expected_pages"]]
    ranks = {name: [] for name in stores}
    print(f"{'question':<28}" + "".join(f"{name:>18}" for name in stores))
    for q in questions:
        row = f"{q['id']:<28}"
        for name, store in stores.items():
            docs = store.similarity_search(q["question"], k=K)
            rank = next((i for i, d in enumerate(docs, 1) if covered_pages(d) & set(q["expected_pages"])), None)
            ranks[name].append(rank)
            label = f"rang {rank}" if rank else "absente"
            if name == "par article":
                label = f"{label} (art. {docs[0].metadata['article']})"
            row += f"{label:>18}"
        print(row)
    print()
    for name, r in ranks.items():
        hit1 = sum(1 for x in r if x == 1)
        hitk = sum(1 for x in r if x)
        mrr = sum(1 / x for x in r if x) / len(r)
        print(f"{name:<16} Hit@1 {hit1}/{len(r)}   Hit@{K} {hitk}/{len(r)}   MRR {mrr:.2f}")
