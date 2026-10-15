"""Évaluation du RAG sur le jeu de questions de référence (eval_questions.json).

Mesure séparément les deux étapes où un RAG peut échouer :
  - la RECHERCHE  : la bonne page est-elle parmi les chunks transmis au LLM ?   (automatique)
  - la GÉNÉRATION : la réponse contient-elle les mots-clés attendus ?           (indicatif, à vérifier à l'œil)
                    les pages citées par le LLM sont-elles les bonnes ?

Usage :
    uv run python evaluate.py              # V1 (chaîne LCEL) avec k = K (config.py)
    uv run python evaluate.py 4            # V1 avec k = 4
    uv run python evaluate.py agentic      # V3 (graphe agentique)
    uv run python evaluate.py tools        # V3 bis (agent à outils)
"""

import json
import re
import sys
import time

from config import K

with open("eval_questions.json", encoding="utf-8") as f:
    QUESTIONS = json.load(f)


def v1_pipeline(k: int):
    """V1 : la chaîne LCEL. Renvoie une fonction question → (pages transmises au LLM, réponse, détail)."""
    from query import build_rag_chain, vector_store

    rag_chain = build_rag_chain(k)

    def answer(question: str, config: dict | None = None):
        pages = [doc.metadata["page"] for doc in vector_store.similarity_search(question, k=k)]
        return pages, rag_chain.invoke(question, config), ""

    return answer


def v3_pipeline():
    """V3 : le graphe agentique. Les pages sont celles qui restent APRÈS routage, recherche et correcteur."""
    from agentic_rag import run

    def answer(question: str, config: dict | None = None):
        final = run(question, verbose=False, config=config)
        pages = [doc.metadata["page"] for doc in final.get("documents", [])]
        detail = f"route {final['route']}, reformulations {final.get('rewrites', 0)}"
        return pages, final["answer"], detail

    return answer


def tools_pipeline():
    """V3 bis : l'agent à outils. Les pages sont celles de tous les résultats d'outils reçus par le LLM."""
    from tool_agent import run

    def answer(question: str, config: dict | None = None):
        final = run(question, verbose=False, config=config)
        pages = [doc.metadata["page"] for doc in final["documents"]]
        detail = "outils : " + (", ".join(final["tool_calls"]) or "aucun")
        return pages, final["answer"], detail

    return answer


def retrieval_rank(pages: list[int], expected: set[int]) -> int | None:
    """Rang (à partir de 1) de la première page attendue parmi les pages transmises, ou None."""
    return next((i for i, page in enumerate(pages, start=1) if page in expected), None)


def missing_keywords(answer: str, keywords: list[str]) -> list[str]:
    """Mots-clés attendus absents de la réponse (comparaison insensible à la casse)."""
    return [kw for kw in keywords if kw.lower() not in answer.lower()]


def cited_pages(answer: str) -> set[int]:
    """Pages citées par le LLM sous la forme « (page N) »."""
    return {int(n) for n in re.findall(r"page\s+(\d+)", answer)}


PIPELINES = {"v1": lambda: v1_pipeline(K), "agentic": v3_pipeline, "tools": tools_pipeline}


def evaluate(answer_fn, label: str) -> None:
    reciprocal_ranks = []  # pour le MRR (questions ayant une page attendue)
    keyword_passes = 0
    citation_checks = []  # True si toutes les pages citées sont attendues
    start = time.time()

    for item in QUESTIONS:
        question, expected = item["question"], set(item["expected_pages"])
        t = time.time()
        pages, answer, detail = answer_fn(question)
        duration = time.time() - t

        # --- 1. Recherche : à quel rang apparaît la première bonne page ? ---
        rank = retrieval_rank(pages, expected)
        if expected:
            reciprocal_ranks.append(1 / rank if rank else 0)
            retrieval = f"✅ rang {rank}" if rank else "❌ absente"
        else:
            retrieval = "— (piège)"

        # --- 2. Génération : les mots-clés attendus sont-ils dans la réponse ? ---
        missing = missing_keywords(answer, item["expected_keywords"])
        keyword_passes += not missing
        generation = "✅" if not missing else f"❌ manque {missing}"

        # --- 3. Citations : les pages citées "(page N)" sont-elles parmi les pages attendues ? ---
        cited = cited_pages(answer)
        if expected and cited:
            citation_checks.append(cited <= expected)
            citation = "✅" if cited <= expected else f"❌ cite {sorted(cited)}"
        else:
            citation = "—"

        print(f"\n[{item['type']}] {question}  ({duration:.0f} s{', ' + detail if detail else ''})")
        print(f"  pages transmises : {pages}  (attendues : {sorted(expected) or 'aucune'})")
        print(f"  recherche  : {retrieval}")
        print(f"  génération : {generation}")
        print(f"  citation   : {citation}")
        print(f"  réponse    : {' '.join(answer.split())}")

    # --- Synthèse ---
    n_retrieval = len(reciprocal_ranks)
    hits = sum(rr > 0 for rr in reciprocal_ranks)
    print(f"\n{'=' * 80}\nRÉSULTATS — {label}  ({time.time() - start:.0f} s)")
    print(f"  Recherche  — bonne page transmise : {hits}/{n_retrieval} ({hits / n_retrieval:.0%})"
          f"   MRR : {sum(reciprocal_ranks) / n_retrieval:.2f}")
    print(f"  Génération — mots-clés présents : {keyword_passes}/{len(QUESTIONS)} ({keyword_passes / len(QUESTIONS):.0%})")
    print(f"  Citations  — pages correctes : {sum(citation_checks)}/{len(citation_checks)}")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else str(K)
    if arg == "agentic":
        evaluate(v3_pipeline(), "V3 agentique")
    elif arg == "tools":
        evaluate(tools_pipeline(), "V3 bis agent à outils")
    else:
        evaluate(v1_pipeline(int(arg)), f"V1 LCEL, k = {arg}")
