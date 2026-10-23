"""Les articles de la Constitution présents dans l'index, pour la politique Cedar de get_article (P8.4, ADR-0076).

Cedar n'a pas d'expressions régulières : la politique autorise get_article pour une LISTE de numéros. Elle est tirée
des clés de l'index (sans vecteurs ni métadonnées : quelques Kio, aucun appel à Bedrock) et écrite dans
infra/layers/gateway/policies/articles.json, que Terraform relit. À relancer après une ré-indexation qui ajoute ou
retire des articles, puis appliquer la couche gateway.

    AWS_PROFILE=rag-dev uv run python scripts/list_articles.py dev
"""

import json
import os
import re
import sys
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # rag_tools n'est pas dans le paquet installé (pyproject.toml)

from rag_tools.tools import ARTICLE_NUMBER, CONSTITUTION_KEY_PREFIX  # noqa: E402

REGION = os.environ.get("AWS_REGION", "eu-west-3")
OUTPUT = ROOT / "infra" / "layers" / "gateway" / "policies" / "articles.json"


def natural(number: str) -> tuple[int, ...]:
    """« 34-1 » après « 34 », « 88-7 » avant « 89 »."""
    return tuple(int(part) for part in number.split("-"))


def article_numbers(keys: list[str]) -> list[str]:
    """constitution-de-1958--article-34-1--alineas-1-2 → « 34-1 » ; les autres textes (Charte…) sont ignorés."""
    numbers = {k[len(CONSTITUTION_KEY_PREFIX):].split("--")[0] for k in keys if k.startswith(CONSTITUTION_KEY_PREFIX)}
    # Seuls les numéros qu'accepte la Lambda : les titres (« II », « Préambule ») ne sont pas des articles.
    return sorted((n for n in numbers if ARTICLE_NUMBER.fullmatch(n)), key=natural)


def main(env: str) -> int:
    session = boto3.Session(region_name=REGION)
    ssm, s3v = session.client("ssm"), session.client("s3vectors")
    bucket, index = (ssm.get_parameter(Name=f"/rag/{env}/vector-store/{k}")["Parameter"]["Value"]
                     for k in ("bucket-name", "index-name"))
    keys, token = [], None
    while True:
        page = s3v.list_vectors(vectorBucketName=bucket, indexName=index, returnData=False, returnMetadata=False,
                                **({"nextToken": token} if token else {}))
        keys += [v["key"] for v in page.get("vectors", [])]
        if not (token := page.get("nextToken")):
            break
    numbers = article_numbers(keys)
    OUTPUT.write_text(json.dumps(numbers, indent=2) + "\n")
    print(f"📜 {len(numbers)} articles ({numbers[0]} … {numbers[-1]}) → {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
