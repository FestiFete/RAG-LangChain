"""V4.2 — Lancer une EXPÉRIENCE LangFuse : une version du RAG exécutée sur tout le dataset, avec des scores.

Chaque question devient une trace reliée au dataset ; chaque évaluateur ajoute un SCORE à la trace.
Dans LangFuse (Datasets → constitution-reference → Runs), on compare les versions côte à côte.

Usage :
    uv run python experiment.py v1
    uv run python experiment.py agentic
    uv run python experiment.py tools
"""

import sys

from langfuse import Evaluation

from evaluate import PIPELINES, cited_pages, missing_keywords, retrieval_rank
from observability import check_connection, flush, get_client, tracing_config
from upload_dataset import DATASET_NAME


# --- LES ÉVALUATEURS : une fonction par critère, qui renvoie un score (Evaluation) --------------------
def retrieval_evaluator(*, output, expected_output, **kwargs):
    expected = set(expected_output["pages"])
    if not expected:  # question piège : pas de page attendue, pas de score de recherche
        return []
    rank = retrieval_rank(output["pages"], expected)
    return Evaluation(name="recherche", value=bool(rank), comment=f"rang {rank}" if rank else "bonne page absente")


def keywords_evaluator(*, output, expected_output, **kwargs):
    missing = missing_keywords(output["answer"], expected_output["keywords"])
    return Evaluation(name="mots_cles", value=not missing, comment=f"manque {missing}" if missing else "tous présents")


def citations_evaluator(*, output, expected_output, **kwargs):
    expected, cited = set(expected_output["pages"]), cited_pages(output["answer"])
    if not expected or not cited:  # rien à vérifier
        return []
    ok = cited <= expected
    return Evaluation(name="citations", value=ok, comment=f"cite {sorted(cited)}, attendu {sorted(expected)}")


# --- L'ÉVALUATEUR DE RUN : un score agrégé pour l'expérience entière ---------------------------------
def averages_evaluator(*, item_results, **kwargs):
    evaluations = []
    for name in ("recherche", "mots_cles", "citations"):
        values = [e.value for r in item_results for e in r.evaluations if e.name == name]
        if values:
            evaluations.append(Evaluation(name=f"moyenne_{name}", value=sum(values) / len(values)))
    return evaluations


if __name__ == "__main__":
    version = sys.argv[1] if len(sys.argv) > 1 else ""
    if version not in PIPELINES:
        sys.exit(__doc__)
    if not check_connection():
        sys.exit("❌ Connexion à LangFuse impossible : vérifie les clés dans le fichier .env")

    answer_fn = PIPELINES[version]()

    # --- LA TÂCHE : ce qu'on exécute pour chaque élément du dataset ---
    def task(*, item, **kwargs):
        # tracing_config : la trace LangChain détaillée (nœuds, LLM, outils) s'imbrique dans celle de l'expérience
        pages, answer, _ = answer_fn(item.input["question"], tracing_config(name=f"rag-{version}", tags=[version]))
        return {"answer": answer, "pages": pages}

    dataset = get_client().get_dataset(DATASET_NAME)
    result = dataset.run_experiment(
        name=f"rag-{version}",
        description=f"Version {version} du RAG sur le jeu de référence",
        task=task,
        evaluators=[retrieval_evaluator, keywords_evaluator, citations_evaluator],
        run_evaluators=[averages_evaluator],
        max_concurrency=1,  # un seul Ollama local : une question à la fois (sinon : mémoire saturée)
        metadata={"version": version},
    )
    flush()
    print(result.format())
