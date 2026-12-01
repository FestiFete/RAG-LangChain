"""P1.2 — Comparer les modèles d'embedding sur la RECHERCHE seule (sans LLM).

Chaque modèle a sa propre collection Chroma (même découpage par article, rag_app.chunking).
Mesures : Hit@1, Hit@4, MRR sur les questions factuelles, et latence d'un embedding de question.

Usage :
    uv run python compare_embeddings.py                 # compare les collections existantes
    uv run python compare_embeddings.py --index-cohere-v3   # (ré)indexe Cohere v3 avec troncature
"""

import json
import sys
import time

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from compare_chunking import covered_pages
from rag_app.chunking import load_articles
from rag_app.config import Settings
from rag_app.providers import build_embeddings

K = 4
CANDIDATES = {  # modèle → collection
    "bge-m3 (Ollama, local)": ("ollama", "bge-m3", "constitution_app"),
    "Titan Text Embeddings V2": ("bedrock", "amazon.titan-embed-text-v2:0", "constitution_titan_v2"),
    "Cohere Embed Multilingual v3": ("bedrock", "cohere.embed-multilingual-v3", "constitution_cohere_v3"),
    "Cohere Embed v4 (eu.)": ("bedrock", "eu.cohere.embed-v4:0", "constitution_cohere_v4"),
}


class TruncatingEmbeddings(Embeddings):
    """Adaptateur : tronque le texte À VECTORISER (le texte complet reste stocké dans la base)."""

    def __init__(self, base: Embeddings, max_chars: int):
        self.base, self.max_chars = base, max_chars

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.base.embed_documents([t[: self.max_chars] for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self.base.embed_query(text[: self.max_chars])


def settings_for(provider: str, model: str) -> Settings:
    return Settings(model_provider=provider, embedding_model=model, aws_profile="rag-dev", _env_file=None)


def index_cohere_v3() -> None:
    _, model, collection = CANDIDATES["Cohere Embed Multilingual v3"]
    embeddings = TruncatingEmbeddings(build_embeddings(settings_for("bedrock", model)), 2048)
    chunks = load_articles("data/constitution.pdf")
    truncated = sum(len(c.page_content) > 2048 for c in chunks)
    Chroma(collection_name=collection, persist_directory="chroma_db").delete_collection()
    Chroma.from_documents(chunks, embeddings, collection_name=collection, persist_directory="chroma_db",
                          collection_metadata={"hnsw:space": "cosine"})
    print(f"Cohere v3 : {len(chunks)} chunks indexés, dont {truncated} tronqués à 2048 caractères pour l'embedding")


if __name__ == "__main__":
    if "--index-cohere-v3" in sys.argv:
        index_cohere_v3()

    sets = {
        "jeu de référence (11 questions, par page)": (
            [q for q in json.load(open("eval_questions.json", encoding="utf-8")) if q["expected_pages"]],
            lambda doc, q: bool(covered_pages(doc) & set(q["expected_pages"])),
        ),
        "jeu difficile (17 questions dont 5 en anglais, par article)": (
            json.load(open("retrieval_hard.json", encoding="utf-8")),
            lambda doc, q: doc.metadata["article"] in q["articles"] and doc.metadata["texte"] == "Constitution de 1958",
        ),
    }
    stores = {}
    for name, (provider, model, collection) in CANDIDATES.items():
        embeddings = build_embeddings(settings_for(provider, model))
        embeddings.embed_query("échauffement")  # la 1re requête ouvre la connexion : on ne la mesure pas
        stores[name] = (embeddings, Chroma(collection_name=collection, embedding_function=embeddings, persist_directory="chroma_db"))

    for set_name, (questions, is_hit) in sets.items():
        print(f"\n=== {set_name}")
        print(f"{'modèle':<30} {'Hit@1':>6} {'Hit@4':>6} {'MRR':>5} {'latence':>9}   pas en #1")
        for name, (embeddings, store) in stores.items():
            ranks, latencies = [], []
            for q in questions:
                t = time.time()
                vector = embeddings.embed_query(q["question"])
                latencies.append(time.time() - t)
                docs = store.similarity_search_by_vector(vector, k=K)
                ranks.append(next((i for i, d in enumerate(docs, 1) if is_hit(d, q)), None))
            n = len(ranks)
            hit1, hitk = sum(r == 1 for r in ranks), sum(bool(r) for r in ranks)
            mrr = sum(1 / r for r in ranks if r) / n
            misses = [q["id"] for q, r in zip(questions, ranks, strict=True) if r != 1]
            latency = sorted(latencies)[n // 2] * 1000  # médiane
            print(f"{name:<30} {hit1:>3}/{n} {hitk:>3}/{n} {mrr:>5.2f} {latency:>6.0f} ms   {misses}")
