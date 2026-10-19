"""P1.3 — Comparer les modèles de génération de l'agent : qualité, fidélité, latence, coût.

Même agent (rag_app), même jeu de référence, même juge de fidélité (qwen3:8b validé en V4) ;
seul le modèle de génération (et l'embedding associé) change, par la configuration.

Usage :
    uv run python compare_models.py
"""

import json
import pickle
import time
from pathlib import Path

from evaluate import cited_pages, missing_keywords, retrieval_rank
from judge import build_judge, is_faithful
from rag_app.agent import ask, build_agent
from rag_app.config import Settings
from rag_app.providers import build_chat_model
from rag_app.store import build_store

# Tarifs Bedrock à la demande, eu-west-3, profil géographique (API AWS Pricing, $ par million de tokens)
PRICES = {"haiku-4.5": (1.10, 5.50), "sonnet-4.6": (3.30, 16.50)}
EMBED_PRICE = 0.12  # Cohere Embed v4, $ par million de tokens en entrée

CONFIGS = {
    "qwen3:8b (local)": dict(model_provider="ollama", llm_model="qwen3:8b",
                             embedding_model="bge-m3", collection="constitution_app"),
    "Claude Haiku 4.5": dict(model_provider="bedrock", llm_model="eu.anthropic.claude-haiku-4-5-20251001-v1:0",
                             embedding_model="eu.cohere.embed-v4:0", collection="constitution_cohere_v4"),
    "Claude Sonnet 4.6": dict(model_provider="bedrock", llm_model="eu.anthropic.claude-sonnet-4-6",
                              embedding_model="eu.cohere.embed-v4:0", collection="constitution_cohere_v4"),
}
PRICE_KEY = {"Claude Haiku 4.5": "haiku-4.5", "Claude Sonnet 4.6": "sonnet-4.6"}
CACHE = Path("chroma_db/compare_models_cache.pkl")  # résultats déjà obtenus (hors git, comme chroma_db/)

def run_model(name, graph, settings, questions) -> list[dict]:
    rows = []
    for q in questions:
        t = time.time()
        result = ask(graph, q["question"], settings)
        latency = time.time() - t
        expected = set(q["expected_pages"])
        pages = [d.metadata["page"] for d in result.documents]
        cited = cited_pages(result.answer)
        rows.append({
            "id": q["id"], "answer": " ".join(result.answer.split()), "latency": latency,
            "in": result.input_tokens, "out": result.output_tokens, "docs": result.documents,
            "retrieval": bool(retrieval_rank(pages, expected)) if expected else None,
            "keywords": not missing_keywords(result.answer, q["expected_keywords"]),
            "citations": (cited <= expected) if expected and cited else None,
        })
        print(f"  [{name}] {q['id']:<28} {latency:5.1f} s  {result.input_tokens:>6} / {result.output_tokens:>4} tokens")
    return rows


if __name__ == "__main__":
    questions = json.load(open("eval_questions.json", encoding="utf-8"))
    judge = build_judge(think=True)
    fallback_judge = build_judge(think=False)
    report = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}

    for name, overrides in CONFIGS.items():
        if name in report:
            print(f"  [{name}] déjà mesuré (cache)")
            continue
        settings = Settings(aws_profile="rag-dev", _env_file=None, **overrides)
        graph = build_agent(build_chat_model(settings), build_store(settings), settings)
        rows = []
        try:
            rows = run_model(name, graph, settings, questions)
        except Exception as error:  # modèle indisponible : on le signale et on passe au suivant
            print(f"  [{name}] ❌ ignoré : {type(error).__name__} — {str(error)[:150]}")
            continue
        report[name] = rows
        CACHE.write_bytes(pickle.dumps(report))


    print("\n--- Fidélité (juge qwen3:8b, sans la question ; refus = fidèle) ---")
    for name, rows in report.items():
        for r in rows:
            if "faithful" in r:
                continue
            try:
                r["faithful"] = is_faithful(judge, r["docs"], r["answer"])
            except Exception:  # sortie illisible du juge avec réflexion : repli sans réflexion
                r["faithful"] = is_faithful(fallback_judge, r["docs"], r["answer"])
    CACHE.write_bytes(pickle.dumps(report))

    def rate(rows, key):
        values = [r[key] for r in rows if r[key] is not None]
        return f"{sum(values)}/{len(values)}"

    print(f"\n{'modèle':<20} {'recherche':>9} {'mots-clés':>9} {'citations':>9} {'fidélité':>8} {'latence':>8} {'tokens/q (in/out)':>18} {'coût / 1000 q':>13}")
    for name, rows in report.items():
        n = len(rows)
        tin, tout = sum(r["in"] for r in rows) / n, sum(r["out"] for r in rows) / n
        latency = sorted(r["latency"] for r in rows)[n // 2]
        if name in PRICE_KEY:
            pin, pout = PRICES[PRICE_KEY[name]]
            cost = 1000 * (tin * pin + tout * pout) / 1e6 + 1000 * 30 * EMBED_PRICE / 1e6  # ~30 tokens d'embedding par question
            cost_txt = f"{cost:8.2f} $"
        else:
            cost_txt = "    0 $ (local)"
        print(f"{name:<20} {rate(rows,'retrieval'):>9} {rate(rows,'keywords'):>9} {rate(rows,'citations'):>9} "
              f"{rate(rows,'faithful'):>8} {latency:6.1f} s {tin:>9.0f} / {tout:<6.0f} {cost_txt:>13}")

    print("\n--- Réponses en échec ---")
    for name, rows in report.items():
        for r in rows:
            fails = [k for k in ("retrieval", "keywords", "citations", "faithful") if r.get(k) is False]
            if fails:
                print(f"[{name}] {r['id']} ❌ {fails}\n   {r['answer'][:260]}")
