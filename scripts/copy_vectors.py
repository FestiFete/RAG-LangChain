"""Copie, sauvegarde et restauration de l'index de vecteurs (P7.5, ADR-0066, ADR-0069) : sans Bedrock.

Les embeddings sont déjà calculés dans l'index source ; on les recopie tels quels (clé, vecteur, métadonnées).
Le résultat est identique à une ré-indexation, à condition que les deux index soient construits pour le MÊME
modèle et la MÊME dimension : vérifié d'abord, dans les contrats des deux couches data.

La copie est un MIROIR idempotent : les clés de la source sont écrites (créées ou remplacées), celles de la cible
absentes de la source sont supprimées. La relancer ne change rien.

    AWS_PROFILE=rag-dev uv run python scripts/copy_vectors.py dev prod                  # copie entre index
    AWS_PROFILE=rag-dev uv run python scripts/copy_vectors.py export dev backups/v.json  # sauvegarde
    AWS_PROFILE=rag-dev uv run python scripts/copy_vectors.py import backups/v.json prod # restauration

La sauvegarde (fichier JSON local, hors dépôt) garde le modèle et la dimension : la restauration refuse un index
construit pour un autre modèle. Elle permet de reconstruire la démo après un destroy intégral (ADR-0069), même
sans accès à Bedrock.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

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


def write(s3v, dst: dict, target: str, vectors: list[dict]) -> int:
    """Écrit les vecteurs dans l'index cible, en miroir (les clés absentes de la source sont supprimées)."""
    existing = {v["key"] for v in list_vectors(s3v, dst["bucket-name"], dst["index-name"])}

    for i in range(0, len(vectors), BATCH):
        batch = [{"key": v["key"], "data": v["data"], "metadata": v.get("metadata", {})} for v in vectors[i:i + BATCH]]
        s3v.put_vectors(vectorBucketName=dst["bucket-name"], indexName=dst["index-name"], vectors=batch)

    stale = sorted(existing - {v["key"] for v in vectors})
    for i in range(0, len(stale), BATCH):
        s3v.delete_vectors(vectorBucketName=dst["bucket-name"], indexName=dst["index-name"], keys=stale[i:i + BATCH])

    copied = len(list_vectors(s3v, dst["bucket-name"], dst["index-name"]))
    print(f"✅ {target} : {copied} vecteurs ({len(stale)} obsolètes supprimés)")
    return 0 if copied == len(vectors) else 1


def same_model(a: dict, b: dict, a_name: str, b_name: str) -> bool:
    for key in ("embedding-model", "dimension"):
        if str(a.get(key)) != str(b.get(key)):
            print(f"❌ {key} différent : {a_name} = {a.get(key)}, {b_name} = {b.get(key)} — refusé")
            return False
    return True


def main(source: str, target: str) -> int:
    session = boto3.Session(region_name=REGION)
    ssm, s3v = session.client("ssm"), session.client("s3vectors")
    src, dst = contract(ssm, source), contract(ssm, target)
    if not same_model(src, dst, source, target):
        return 1
    vectors = list_vectors(s3v, src["bucket-name"], src["index-name"])
    print(f"{source} → {target} : {len(vectors)} vecteurs ({src['embedding-model']}, {src['dimension']} dimensions)")
    return write(s3v, dst, target, vectors)


def export(source: str, path: str) -> int:
    session = boto3.Session(region_name=REGION)
    src = contract(session.client("ssm"), source)
    vectors = list_vectors(session.client("s3vectors"), src["bucket-name"], src["index-name"])
    if not vectors:
        print(f"❌ index {source} vide : rien à sauvegarder")
        return 1
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    backup = {"source": source, "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "embedding-model": src["embedding-model"], "dimension": src["dimension"],
              "vectors": [{"key": v["key"], "data": v["data"], "metadata": v.get("metadata", {})} for v in vectors]}
    Path(path).write_text(json.dumps(backup))
    print(f"✅ {len(vectors)} vecteurs de {source} sauvegardés dans {path} ({Path(path).stat().st_size // 1024} Kio)")
    return 0


def restore(path: str, target: str) -> int:
    backup = json.loads(Path(path).read_text())
    session = boto3.Session(region_name=REGION)
    dst = contract(session.client("ssm"), target)
    if not same_model(backup, dst, path, target):
        return 1
    print(f"{path} → {target} : {len(backup['vectors'])} vecteurs (sauvegarde du {backup['exported_at']})")
    return write(session.client("s3vectors"), dst, target, backup["vectors"])


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "export":
        sys.exit(export(args[1], args[2]))
    if len(args) == 3 and args[0] == "import":
        sys.exit(restore(args[1], args[2]))
    if len(args) == 2:
        sys.exit(main(args[0], args[1]))
    print(__doc__)
    sys.exit(2)
