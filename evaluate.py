"""Évaluation du RAG sur le jeu de questions de référence (eval_questions.json).

Mesure séparément les deux étapes où un RAG peut échouer :
  - la RECHERCHE  : la bonne page est-elle parmi les chunks transmis au LLM ?   (automatique)
  - la GÉNÉRATION : la réponse contient-elle les mots-clés attendus ?           (indicatif, à vérifier à l'œil)
                    les pages citées par le LLM sont-elles les bonnes ?

Usage :
    uv run python evaluate.py              # V1 (chaîne LCEL) avec k = K (config.py)
    uv run python evaluate.py 4            # V1 avec k = 4
    uv run python evaluate.py v1-articles  # V1 sur le découpage par article (piste 1)
    uv run python evaluate.py agentic      # V3 (graphe agentique)
    uv run python evaluate.py tools        # V3 bis (agent à outils)
    uv run python evaluate.py app          # paquet de production rag_app (variables RAG_*)
    AWS_PROFILE=rag-dev uv run python evaluate.py lambda   # la Lambda DÉPLOYÉE (appels signés, P3.5)
    uv run python evaluate.py lambda --gate                # garde-fou de la CI : code de sortie 1 sous les seuils (P6.3)
    uv run python evaluate.py lambda --gate --qualifier 7  # une version PRÉCISE, avant qu'elle soit servie (P7.4)
    RAG_API_COMPONENT=bff AWS_PROFILE=rag-dev uv run python evaluate.py lambda --gate  # l'agent sur AgentCore, par le BFF (P8.9)
"""

import json
import re
import sys
import time

from config import COLLECTION_ARTICLES, K

with open("eval_questions.json", encoding="utf-8") as f:
    QUESTIONS = json.load(f)


def v1_pipeline(k: int, collection: str | None = None):
    """V1 : la chaîne LCEL. Renvoie une fonction question → (chunks transmis au LLM, réponse, détail).

    collection : une autre collection Chroma (ex. le découpage par article), sinon la collection d'origine.
    """
    from langchain_chroma import Chroma

    from config import CHROMA_DIR
    from query import build_rag_chain, vector_store

    if collection:
        vector_store = Chroma(collection_name=collection, embedding_function=vector_store.embeddings, persist_directory=CHROMA_DIR)
    rag_chain = build_rag_chain(k, vector_store)

    def answer(question: str, config: dict | None = None):
        docs = vector_store.similarity_search(question, k=k)
        return docs, rag_chain.invoke(question, config), ""

    return answer


def v3_pipeline():
    """V3 : le graphe agentique. Les chunks sont ceux qui restent APRÈS routage, recherche et correcteur."""
    from agentic_rag import run

    def answer(question: str, config: dict | None = None):
        final = run(question, verbose=False, config=config)
        detail = f"route {final['route']}, reformulations {final.get('rewrites', 0)}"
        return final.get("documents", []), final["answer"], detail

    return answer


def tools_pipeline():
    """V3 bis : l'agent à outils. Les chunks sont ceux de tous les résultats d'outils reçus par le LLM."""
    from tool_agent import run

    def answer(question: str, config: dict | None = None):
        final = run(question, verbose=False, config=config)
        detail = "outils : " + (", ".join(final["tool_calls"]) or "aucun")
        return final["documents"], final["answer"], detail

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


PIPELINES = {
    "v1": lambda: v1_pipeline(K),
    "v1-articles": lambda: v1_pipeline(K, COLLECTION_ARTICLES),  # piste 1 : découpage par article
    "agentic": v3_pipeline,
    "tools": tools_pipeline,
    "app": lambda: app_pipeline(),  # paquet de production (src/rag_app), configuré par RAG_*
    "lambda": lambda: lambda_pipeline(sys.argv[sys.argv.index("--qualifier") + 1] if "--qualifier" in sys.argv else None),  # la Lambda déployée, via sa Function URL (appels signés SigV4)
}


def app_pipeline():
    """Paquet de production rag_app (agent à outils), configuré par les variables d'environnement RAG_*."""
    from rag_app.agent import ask
    from rag_app.config import get_settings
    from rag_app.handler import get_graph  # outils locaux ou Gateway, selon RAG_TOOLS_SOURCE (P8.5)

    settings = get_settings()
    graph = get_graph()

    def answer(question: str, config: dict | None = None):
        result = ask(graph, question, settings, config)
        return result.documents, result.answer, "outils : " + (", ".join(result.tool_calls) or "aucun")

    return answer


def lambda_pipeline(qualifier: str | None = None):
    """La Lambda DÉPLOYÉE : même jeu de questions, mais à travers HTTPS, IAM, l'image et la configuration réelles.

    L'API renvoie des sources {texte, article, alineas, pages} : on les convertit en documents dont la
    « page » est la première page de l'article, comme dans les métadonnées des chunks.
    """
    import boto3
    from langchain_core.documents import Document

    from call_api import ask as call_url
    from call_api import invoke

    session = boto3.Session()

    def answer(question: str, config: dict | None = None):
        # Une version donnée : appel direct par son numéro ; sinon, la Function URL (la version servie).
        status, body, _ = invoke(session, question, qualifier) if qualifier else call_url(session, question)
        if status != 200:
            return [], f"HTTP {status} : {body.get('error')}", "erreur"
        docs = [Document(page_content="", metadata={**s, "page": int(str(s["pages"]).split("-")[0])})
                for s in body["sources"]]
        return docs, body["answer"], f"request_id {body['request_id'][:8]}"

    return answer


# Seuils du garde-fou (P6.3, ADR-0058). Mesure de référence sur la Lambda (P3.5) : 100 % / 100 % / 100 %.
# Un peu de marge : le LLM n'est pas parfaitement déterministe ; une vraie régression passe largement dessous.
GATE = {"recherche": 0.90, "mots_cles": 0.85, "citations": 0.90}


def evaluate(answer_fn, label: str) -> dict:
    reciprocal_ranks = []  # pour le MRR (questions ayant une page attendue)
    keyword_passes = 0
    citation_checks = []  # True si toutes les pages citées sont attendues
    errors = 0  # réponses en erreur (HTTP ≠ 200)
    start = time.time()

    for item in QUESTIONS:
        question, expected = item["question"], set(item["expected_pages"])
        t = time.time()
        docs, answer, detail = answer_fn(question)
        errors += detail == "erreur"
        pages = [doc.metadata["page"] for doc in docs]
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
    print(f"  Erreurs    — {errors}/{len(QUESTIONS)}")

    return {
        "recherche": hits / n_retrieval,
        "mots_cles": keyword_passes / len(QUESTIONS),
        "citations": sum(citation_checks) / len(citation_checks) if citation_checks else 0.0,
        "erreurs": errors,
    }


def gate(scores: dict) -> bool:
    """Garde-fou : aucune erreur, et chaque score au moins égal à son seuil. Affiche chaque verdict."""
    checks = [("erreurs", scores["erreurs"], "= 0", scores["erreurs"] == 0)]
    checks += [(name, scores[name], f"≥ {GATE[name]:.0%}", scores[name] >= GATE[name]) for name in GATE]
    print("\nGARDE-FOU")
    for name, value, rule, ok in checks:
        shown = value if name == "erreurs" else f"{value:.0%}"
        print(f"  {'✅' if ok else '❌'} {name} : {shown} (attendu {rule})")
    return all(ok for *_, ok in checks)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else str(K)
    if arg == "agentic":
        evaluate(v3_pipeline(), "V3 agentique")
    elif arg == "tools":
        evaluate(tools_pipeline(), "V3 bis agent à outils")
    elif arg == "app":
        evaluate(PIPELINES[arg](), "paquet rag_app (agent à outils)")
    elif arg == "lambda":
        scores = evaluate(PIPELINES[arg](), "Lambda déployée (Function URL, appels signés)")
        if "--gate" in sys.argv and not gate(scores):
            sys.exit(1)  # la CI s'arrête : une régression de qualité ne passe pas
    elif arg == "v1-articles":
        evaluate(PIPELINES[arg](), f"V1 LCEL, découpage par article, k = {K}")
    else:
        evaluate(v1_pipeline(int(arg)), f"V1 LCEL, k = {arg}")
