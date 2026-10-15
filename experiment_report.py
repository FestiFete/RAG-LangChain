"""V4.3 — Rapport : comparer les dernières expériences question par question, via l'API LangFuse.

Pour chaque version (dernière expérience de chaque nom), affiche les scores de chaque question.

Usage :
    uv run python experiment_report.py                  # scores de toutes les questions
    uv run python experiment_report.py --infideles      # + le détail des réponses jugées infidèles
"""

import sys
from datetime import datetime, timedelta, timezone

from observability import get_client

VERSIONS = ["rag-v1", "rag-v1-articles", "rag-agentic", "rag-tools"]
SCORES = ["recherche", "mots_cles", "citations", "fidelite"]
SYMBOL = {1: "✅", 0: "❌", None: "·"}


def latest_experiments(api, since: datetime) -> dict:
    """Dernière expérience de chaque version (le nom LangFuse est « rag-v1 - <horodatage> »)."""
    latest = {}
    for exp in api.experiments.list(from_start_time=since, limit=50).data:
        base = exp.name.split(" - ")[0]
        if base in VERSIONS and (base not in latest or exp.start_time > latest[base].start_time):
            latest[base] = exp
    return latest


if __name__ == "__main__":
    show_unfaithful = "--infideles" in sys.argv
    api = get_client().api
    since = datetime.now(timezone.utc) - timedelta(days=7)
    experiments = latest_experiments(api, since)

    table = {}  # question_id → version → {score: valeur}
    unfaithful = []
    for version, exp in experiments.items():
        items = api.experiments.list_items(from_start_time=since, experiment_id=exp.id, limit=100).data
        for item in items:
            scores = api.scores.get_many(trace_id=item.trace_id, fields="core,details", limit=20).data
            values = {s.name: int(s.value) for s in scores if s.name in SCORES}
            question_id = item.experiment_item_id.removeprefix("constitution-reference-")
            table.setdefault(question_id, {})[version] = values
            if show_unfaithful and values.get("fidelite") == 0:
                root = api.observations.get_many(trace_id=item.trace_id, is_root_observation=True, fields="core,io", limit=1).data
                unfaithful.append((version, question_id, root[0].output if root else None))

    print(f"{'question':<28}" + "".join(f"{v.removeprefix('rag-'):^14}" for v in VERSIONS))
    print(f"{'(rech. mots cit. fid.)':<28}" + "".join(f"{'':^14}" for _ in VERSIONS))
    for question_id in sorted(table):
        row = f"{question_id:<28}"
        for version in VERSIONS:
            values = table[question_id].get(version, {})
            row += f"{' '.join(SYMBOL[values.get(s)] for s in SCORES):^14}"
        print(row)

    for version in VERSIONS:
        fid = [table[q][version]["fidelite"] for q in table if "fidelite" in table[q].get(version, {})]
        if fid:
            print(f"\n{version} — fidélité : {sum(fid)}/{len(fid)}", end="")
    print()

    for version, question_id, output in unfaithful:
        print(f"\n❌ {version} / {question_id}\n   {str(output)[:400]}")
