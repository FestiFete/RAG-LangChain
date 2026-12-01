"""Mesurer la RECHERCHE seule, sans LLM, avec le code et la configuration de la Lambda d'outils (harness, ADR-0097).

Chaque question de retrieval_hard.json attend un ou plusieurs articles. Le script appelle search_constitution
exactement comme la Lambda : même code (rag_tools.tools), même index, même modèle d'embedding (lus dans la
configuration de la Lambda déployée), même k. Il mesure :

  - Hit@1, Hit@k et MRR@k : ce que l'agent reçoit vraiment (k = RAG_RETRIEVAL_K de la Lambda) ;
  - « rattrapables » : les questions dont le bon article est hors des k premiers mais dans les --depth premiers.
    C'est le gain MAXIMAL qu'un reranker pourrait apporter (Q22, bench E2) : s'il est nul, un reranker est inutile.

Coût : deux embeddings Cohere par question (≈ 34 pour le jeu de 17), quelques fractions de centime.

    AWS_PROFILE=rag-dev uv run python scripts/evaluate_retrieval.py dev
    AWS_PROFILE=rag-dev uv run python scripts/evaluate_retrieval.py dev --depth 30 --min-hit-k 0.9   # garde-fou
    AWS_PROFILE=rag-dev uv run python scripts/evaluate_retrieval.py dev --rerank cohere.rerank-v3-5:0  # bench E2

Avec --rerank, les --depth premiers passages sont RECLASSÉS par le modèle (Bedrock, --rerank-region : pas de reranker
à Paris), et les k premiers après reclassement sont ce que l'agent recevrait : le gain RÉEL d'un reranker, mesuré
sans rien déployer. Coût : une requête de reclassement par question (Cohere Rerank 3.5 : 2 $ pour 1 000 requêtes).
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag_tools.tools import Tools, VectorIndex  # noqa: E402  (src/ n'est pas un paquet installé pour rag_tools)

REGION = os.environ.get("AWS_REGION", "eu-west-3")
CONSTITUTION = "Constitution de 1958"


def first_hit_rank(passages: list[dict], articles: list[str]) -> int | None:
    """Rang (1, 2…) du premier passage d'un article attendu de la Constitution ; None s'il n'y en a pas."""
    for rank, passage in enumerate(passages, 1):
        if passage.get("texte") == CONSTITUTION and str(passage.get("article")) in articles:
            return rank
    return None


@dataclass
class Report:
    n: int
    k: int
    hit1: int
    hitk: int
    mrr: float
    recoverable: list[str]  # hors des k premiers, dans les --depth premiers : ce qu'un reranker pourrait remonter
    missing: list[str]  # absents même des --depth premiers : aucun reranker ne les remontera


def summarize(ids: list[str], ranks_k: list[int | None], ranks_deep: list[int | None], k: int) -> Report:
    n = len(ids)
    return Report(
        n=n,
        k=k,
        hit1=sum(r == 1 for r in ranks_k),
        hitk=sum(r is not None for r in ranks_k),
        mrr=sum(1 / r for r in ranks_k if r) / n if n else 0.0,
        recoverable=[i for i, rk, rd in zip(ids, ranks_k, ranks_deep, strict=True) if rk is None and rd is not None],
        missing=[i for i, rk, rd in zip(ids, ranks_k, ranks_deep, strict=True) if rk is None and rd is None],
    )


def rerank(client, model: str, query: str, passages: list[dict]) -> list[dict]:
    """Les passages reclassés par le modèle, du plus au moins pertinent (API Cohere Rerank sur Bedrock)."""
    body = {"query": query, "documents": [p["text"] for p in passages], "top_n": len(passages), "api_version": 2}
    reply = json.loads(client.invoke_model(modelId=model, body=json.dumps(body))["body"].read())
    return [passages[r["index"]] for r in reply["results"]]


def lambda_settings(session, env: str) -> dict[str, str]:
    """La configuration de la Lambda d'outils DÉPLOYÉE : la mesure porte sur ce que la dev sert vraiment."""
    function = session.client("ssm").get_parameter(Name=f"/rag/{env}/tools/function-name")["Parameter"]["Value"]
    config = session.client("lambda").get_function_configuration(FunctionName=function)
    return config["Environment"]["Variables"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("env", choices=["dev", "prod"])
    parser.add_argument("--questions", type=Path, default=ROOT / "retrieval_hard.json")
    parser.add_argument("--depth", type=int, default=20, help="profondeur de la recherche « large » (défaut 20)")
    parser.add_argument("--min-hit-k", type=float, default=None, help="seuil de Hit@k (0-1) : en dessous, code 1")
    parser.add_argument("--rerank", default=None, help="modèle de reclassement (ex. cohere.rerank-v3-5:0) : bench E2")
    parser.add_argument("--rerank-region", default="eu-central-1", help="région du reranker (défaut Francfort)")
    args = parser.parse_args()

    import boto3

    session = boto3.Session(region_name=REGION)
    variables = lambda_settings(session, args.env)
    k = int(variables.get("RAG_RETRIEVAL_K", "4"))
    common = dict(
        s3vectors=session.client("s3vectors"),
        bedrock=session.client("bedrock-runtime"),
        index=VectorIndex(variables["RAG_S3_VECTOR_BUCKET"], variables["RAG_S3_VECTOR_INDEX"]),
        embedding_model=variables["RAG_EMBEDDING_MODEL"],
    )
    served, deep = Tools(k=k, **common), Tools(k=max(args.depth, k), **common)

    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    # Le reranker a un quota bas (ThrottlingException constatée au 2e passage) : nouvelles tentatives espacées.
    from botocore.config import Config
    reranker = session.client("bedrock-runtime", region_name=args.rerank_region,
                              config=Config(retries={"mode": "adaptive", "max_attempts": 10})) if args.rerank else None
    ids, ranks_k, ranks_deep, ranks_rr = [], [], [], []
    for q in questions:
        ids.append(q["id"])
        ranks_k.append(first_hit_rank(served.search_constitution(q["question"])["passages"], q["articles"]))
        candidates = deep.search_constitution(q["question"])["passages"]
        ranks_deep.append(first_hit_rank(candidates, q["articles"]))
        line = f"  {q['id']:<24} rang servi {ranks_k[-1] or '-':>2}   rang sur {args.depth} : {ranks_deep[-1] or '-':>2}"
        if reranker:
            rank = first_hit_rank(rerank(reranker, args.rerank, q["question"], candidates), q["articles"])
            ranks_rr.append(rank if rank and rank <= k else None)  # ce que l'agent recevrait : les k premiers
            line += f"   après reclassement : {rank or '-'}"
        print(line)

    r = summarize(ids, ranks_k, ranks_deep, k)
    print(f"\n{args.env} — {r.n} questions ({args.questions.name}), k = {r.k}, modèle {common['embedding_model']}")
    print(f"  Hit@1 {r.hit1}/{r.n}   Hit@{r.k} {r.hitk}/{r.n}   MRR@{r.k} {r.mrr:.2f}")
    print(f"  Rattrapables par un reranker (rang {r.k + 1} à {args.depth}) : {len(r.recoverable)} {r.recoverable}")
    print(f"  Absents des {args.depth} premiers : {len(r.missing)} {r.missing}")
    if reranker:
        rr = summarize(ids, ranks_rr, ranks_deep, k)
        print(f"\n  Avec {args.rerank} sur les {args.depth} premiers : Hit@1 {rr.hit1}/{rr.n}   "
              f"Hit@{rr.k} {rr.hitk}/{rr.n}   MRR@{rr.k} {rr.mrr:.2f}")

    if args.min_hit_k is not None and r.hitk / r.n < args.min_hit_k:
        print(f"\n❌ Hit@{r.k} {r.hitk / r.n:.0%} < seuil {args.min_hit_k:.0%}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
