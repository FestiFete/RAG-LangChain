"""Banc E2 (Q22) : la variante « extraits enrichis » (contextual retrieval), mesurée HORS LIGNE, sans toucher à l'index.

Chaque extrait de l'index reçoit une ou deux phrases de contexte, écrites par Claude Haiku avec les mots courants
qu'un citoyen emploierait ; on recalcule son embedding (Cohere Embed v4, comme à l'ingestion) sur « contexte +
extrait », puis on rejoue les questions de retrieval_hard.json en local (cosinus, comme S3 Vectors). La référence
est recalculée de la même façon sur les vecteurs actuels : les deux colonnes sont comparables.

    AWS_PROFILE=rag-dev uv run python scripts/copy_vectors.py export dev /tmp/vectors-dev.json
    AWS_PROFILE=rag-dev uv run python scripts/bench_contextual.py /tmp/vectors-dev.json

Coût mesuré : environ 146 appels à Haiku (≈ 0,10 $) et 146 + 2 × 50 embeddings (fractions de centime). Les
contextes sont gardés à côté du fichier d'export (…-contextes.json) : un second passage ne les régénère pas.
"""

import json
import math
import sys
from pathlib import Path

import boto3

REGION = "eu-west-3"
ROOT = Path(__file__).resolve().parents[1]
LLM = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"
K = 4
CONSTITUTION = "Constitution de 1958"
PROMPT = (
    "Voici un extrait de la Constitution française de 1958.\n\n{extrait}\n\n"
    "En une ou deux phrases simples, dis de quoi parle cet extrait, avec les mots courants qu'un citoyen "
    "emploierait pour poser une question à ce sujet (sans citer le numéro de l'article). "
    "Réponds uniquement par ces phrases."
)


def normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def embed(bedrock, model: str, texts: list[str], input_type: str) -> list[list[float]]:
    """Cohere Embed v4 par lots de 96 (limite de l'API), normalisés comme à l'ingestion et dans la Lambda."""
    vectors = []
    for start in range(0, len(texts), 96):
        body = {"input_type": input_type, "texts": [t.replace("\n", " ") for t in texts[start:start + 96]]}
        reply = json.loads(bedrock.invoke_model(modelId=model, body=json.dumps(body))["body"].read())["embeddings"]
        vectors += [normalize(v) for v in (reply["float"] if isinstance(reply, dict) else reply)]
    return vectors


def context(bedrock, text: str) -> str:
    reply = bedrock.converse(modelId=LLM, messages=[{"role": "user", "content": [{"text": PROMPT.format(extrait=text)}]}],
                             inferenceConfig={"maxTokens": 150, "temperature": 0})
    return reply["output"]["message"]["content"][0]["text"].strip()


def ranks(queries: list[list[float]], docs: list[list[float]], metadata: list[dict], questions: list[dict]) -> list:
    """Rang (1…) du premier extrait d'un article attendu, parmi les K premiers ; None sinon."""
    out = []
    for vector, q in zip(queries, questions, strict=True):
        order = sorted(range(len(docs)), key=lambda i: -sum(a * b for a, b in zip(vector, docs[i], strict=True)))
        found = next((r for r, i in enumerate(order[:K], 1)
                      if metadata[i].get("texte") == CONSTITUTION and str(metadata[i].get("article")) in q["articles"]),
                     None)
        out.append(found)
    return out


def report(label: str, found: list) -> str:
    n = len(found)
    hit1, hitk = sum(r == 1 for r in found), sum(r is not None for r in found)
    mrr = sum(1 / r for r in found if r) / n
    return f"  {label:<22} Hit@1 {hit1}/{n}   Hit@{K} {hitk}/{n}   MRR@{K} {mrr:.2f}"


def main(export: str) -> int:
    data = json.loads(Path(export).read_text(encoding="utf-8"))
    vectors, model = data["vectors"], data["embedding-model"]
    metadata = [v["metadata"] for v in vectors]
    texts = [m["_page_content"] for m in metadata]
    questions = json.loads((ROOT / "retrieval_hard.json").read_text(encoding="utf-8"))
    bedrock = boto3.Session(region_name=REGION).client("bedrock-runtime")

    cache = Path(export).with_name(Path(export).stem + "-contextes.json")
    contexts = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    for v, text in zip(vectors, texts, strict=True):
        if v["key"] not in contexts:
            contexts[v["key"]] = context(bedrock, text)
            cache.write_text(json.dumps(contexts, ensure_ascii=False, indent=1), encoding="utf-8")
    enriched = embed(bedrock, model, [f"{contexts[v['key']]}\n\n{t}" for v, t in zip(vectors, texts, strict=True)],
                     "search_document")

    queries = embed(bedrock, model, [q["question"] for q in questions], "search_query")
    baseline = ranks(queries, [normalize(v["data"]["float32"]) for v in vectors], metadata, questions)
    contextual = ranks(queries, enriched, metadata, questions)

    print(f"{len(questions)} questions, {len(vectors)} extraits, {model}, k = {K}")
    print(report("référence (index actuel)", baseline))
    print(report("extraits enrichis", contextual))
    for q, b, c in zip(questions, baseline, contextual, strict=True):
        if (b is None) != (c is None):
            print(f"    {'gagnée' if c else 'perdue'} : {q['id']} ({b or '-'} → {c or '-'})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
