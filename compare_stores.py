"""P2.4 — Vérifier que S3 Vectors (production) donne les mêmes résultats que Chroma (local).

Même modèle d'embedding (Cohere Embed v4), même découpage : seules les bases diffèrent.

Usage :
    uv run python compare_stores.py
"""

import json

from rag_app.config import Settings
from rag_app.store import ChromaArticleStore, S3VectorsArticleStore

COMMON = dict(model_provider="bedrock", embedding_model="eu.cohere.embed-v4:0", aws_profile="rag-dev", _env_file=None)
K = 4


def article_ids(docs) -> list[str]:
    return [f"{d.metadata['texte'][:12]}/{d.metadata['article']}/{d.metadata['alineas']}" for d in docs]


if __name__ == "__main__":
    chroma = ChromaArticleStore(Settings(collection="constitution_cohere_v4", **COMMON))
    s3 = S3VectorsArticleStore(Settings(vector_store="s3vectors", s3_vector_bucket="rag-dev-vectors", **COMMON))

    questions = [q["question"] for q in json.load(open("eval_questions.json", encoding="utf-8"))]
    questions += [q["question"] for q in json.load(open("retrieval_hard.json", encoding="utf-8"))]

    same_top1 = same_set = 0
    for q in questions:
        a, b = article_ids(chroma.search(q, K)), article_ids(s3.search(q, K))
        same_top1 += a[0] == b[0]
        same_set += set(a) == set(b)
        if a != b:
            print(f"≠ {q[:60]:60} chroma {a}\n  {'':60} s3     {b}")
    print(f"\nRecherche sémantique ({len(questions)} questions) : même #1 {same_top1}/{len(questions)}, "
          f"mêmes 4 résultats {same_set}/{len(questions)}")

    for number in ["49", "49-3", "premier", "34-1", "7", "120"]:
        a, b = article_ids(chroma.get_article(number)), article_ids(s3.get_article(number))
        print(f"get_article({number!r:10}) chroma {a}  s3 {b}  {'✅' if a == b else '❌'}")
