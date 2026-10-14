"""Évaluation du RAG sur le jeu de questions de référence (eval_questions.json).

Mesure séparément les deux étapes où un RAG peut échouer :
  - la RECHERCHE  : la bonne page est-elle parmi les k chunks récupérés ?   (automatique)
  - la GÉNÉRATION : la réponse contient-elle les mots-clés attendus ?       (indicatif, à vérifier à l'œil)
                    les pages citées par le LLM sont-elles les bonnes ?

Usage :
    uv run python evaluate.py          # avec k = K (config.py)
    uv run python evaluate.py 1        # avec k = 1
"""

import json
import re
import sys
import time

from config import K
from query import build_rag_chain, vector_store

with open("eval_questions.json", encoding="utf-8") as f:
    QUESTIONS = json.load(f)


def evaluate(k: int) -> None:
    rag_chain = build_rag_chain(k)
    reciprocal_ranks = []  # pour le MRR (questions ayant une page attendue)
    keyword_passes = 0
    citation_checks = []  # True si toutes les pages citées sont attendues
    start = time.time()

    for item in QUESTIONS:
        question, expected = item["question"], set(item["expected_pages"])

        # --- 1. Recherche : à quel rang apparaît la première bonne page ? ---
        retrieved = [doc.metadata["page"] for doc in vector_store.similarity_search(question, k=k)]
        rank = next((i for i, page in enumerate(retrieved, start=1) if page in expected), None)
        if expected:
            reciprocal_ranks.append(1 / rank if rank else 0)
            retrieval = f"✅ rang {rank}" if rank else "❌ absente"
        else:
            retrieval = "— (piège)"

        # --- 2. Génération : les mots-clés attendus sont-ils dans la réponse ? ---
        answer = rag_chain.invoke(question)
        missing = [kw for kw in item["expected_keywords"] if kw.lower() not in answer.lower()]
        keyword_passes += not missing
        generation = "✅" if not missing else f"❌ manque {missing}"

        # --- 3. Citations : les pages citées "(page N)" sont-elles parmi les pages attendues ? ---
        cited = {int(n) for n in re.findall(r"page\s+(\d+)", answer)}
        if expected and cited:
            citation_checks.append(cited <= expected)
            citation = "✅" if cited <= expected else f"❌ cite {sorted(cited)}"
        else:
            citation = "—"

        print(f"\n[{item['type']}] {question}")
        print(f"  pages récupérées : {retrieved}  (attendues : {sorted(expected) or 'aucune'})")
        print(f"  recherche  : {retrieval}")
        print(f"  génération : {generation}")
        print(f"  citation   : {citation}")
        print(f"  réponse    : {' '.join(answer.split())}")

    # --- Synthèse ---
    n_retrieval = len(reciprocal_ranks)
    hits = sum(rr > 0 for rr in reciprocal_ranks)
    print(f"\n{'=' * 80}\nRÉSULTATS avec k = {k}  ({time.time() - start:.0f} s)")
    print(f"  Recherche  — Hit@{k} : {hits}/{n_retrieval} ({hits / n_retrieval:.0%})"
          f"   MRR : {sum(reciprocal_ranks) / n_retrieval:.2f}")
    print(f"  Génération — mots-clés présents : {keyword_passes}/{len(QUESTIONS)} ({keyword_passes / len(QUESTIONS):.0%})")
    print(f"  Citations  — pages correctes : {sum(citation_checks)}/{len(citation_checks)}")


if __name__ == "__main__":
    evaluate(int(sys.argv[1]) if len(sys.argv) > 1 else K)
