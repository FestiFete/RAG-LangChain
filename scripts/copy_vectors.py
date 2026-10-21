"""Copie l'index de vecteurs d'un environnement vers un autre (P7.5, ADR-0066) : sans Bedrock, sans recalcul.

Les embeddings sont déjà calculés dans l'index source ; on les recopie tels quels (clé, vecteur, métadonnées).
Le résultat est identique à une ré-indexation, à condition que les deux index soient construits pour le MÊME
modèle et la MÊME dimension : vérifié d'abord, dans les contrats des deux couches data.

La copie est un MIROIR idempotent : les clés de la source sont écrites (créées ou remplacées), celles de la cible
absentes de la source sont supprimées. La relancer ne change rien.

    AWS_PROFILE=rag-dev uv run python scripts/copy_vectors.py dev prod
"""

import os
import sys

import boto3

REGION = os.environ.get("AWS_REGION", "eu-west-3")
BATCH = 100  # PutVectors / DeleteVectors : jusqu'à 500 par appel ; 100 reste loin des limites de taille


def contract(ssm, env: str) -> dict[str, str]:
    path = f"/rag/{env}/vector-store"
    names = [f"{path}/{k}" for k in ("bucket-name", "index-name", "embedding-model", "dimension")]
    params = ssm.get_parameters(Names=names)["Parameters"]
    return {p["Name"].rsplit("/", 1)[1]: p["Value"] for p in params}


def list_vectors(s3v, bucket: str, index: str) -> list[dict]:
    vectors, token = [], None
    while True:
        kwargs = {"vectorBucketName": bucket, "indexName": index, "returnData": True, "returnMetadata": True}
        page = s3v.list_vectors(**kwargs, **({"nextToken": token} if token else {}))
        vectors += page.get("vectors", [])
        token = page.get("nextToken")
        if not token:
            return vectors


def main(source: str, target: str) -> int:
    session = boto3.Session(region_name=REGION)
    ssm, s3v = session.client("ssm"), session.client("s3vectors")
    src, dst = contract(ssm, source), contract(ssm, target)
    for key in ("embedding-model", "dimension"):
        if src.get(key) != dst.get(key):
            print(f"❌ {key} différent : {source} = {src.get(key)}, {target} = {dst.get(key)} — copie refusée")
            return 1

    vectors = list_vectors(s3v, src["bucket-name"], src["index-name"])
    existing = {v["key"] for v in list_vectors(s3v, dst["bucket-name"], dst["index-name"])}
    print(f"{source} → {target} : {len(vectors)} vecteurs ({src['embedding-model']}, {src['dimension']} dimensions)")

    for i in range(0, len(vectors), BATCH):
        batch = [{"key": v["key"], "data": v["data"], "metadata": v.get("metadata", {})} for v in vectors[i:i + BATCH]]
        s3v.put_vectors(vectorBucketName=dst["bucket-name"], indexName=dst["index-name"], vectors=batch)

    stale = sorted(existing - {v["key"] for v in vectors})
    for i in range(0, len(stale), BATCH):
        s3v.delete_vectors(vectorBucketName=dst["bucket-name"], indexName=dst["index-name"], keys=stale[i:i + BATCH])

    copied = len(list_vectors(s3v, dst["bucket-name"], dst["index-name"]))
    print(f"✅ {target} : {copied} vecteurs ({len(stale)} obsolètes supprimés)")
    return 0 if copied == len(vectors) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
