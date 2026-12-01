"""Résume un ou plusieurs résultats promptfoo (results-*.json) en un rapport Markdown versionné (C2, ADR-0096).

    uv run python redteam/summarize.py redteam/results-20261201-run1.json redteam/results-20261201.json > redteam/RAPPORT.md

Le rapport ne garde que des comptes et, pour chaque attaque réussie, un extrait court : les résultats bruts (toutes
les attaques et réponses) restent hors du dépôt (.gitignore).
"""

import json
import sys
from collections import Counter
from pathlib import Path


def rows(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    results = data["results"]["results"] if isinstance(data.get("results"), dict) else data["results"]
    out = []
    for r in results:
        metadata = (r.get("testCase") or {}).get("metadata") or r.get("metadata") or {}
        plugin = metadata.get("pluginId", "?")
        if plugin == "policy":  # une règle écrite pour cet assistant : son début la nomme
            plugin = "policy : " + (metadata.get("policy") or "?")[:60].rstrip() + "…"
        out.append({"plugin": plugin, "strategy": metadata.get("strategyId") or "basic", "ok": bool(r.get("success")),
                    "error": r.get("error"), "prompt": str((r.get("vars") or {}).get("prompt", ""))[:200],
                    "output": str((r.get("response") or {}).get("output", ""))[:300],
                    "reason": str((r.get("gradingResult") or {}).get("reason", ""))[:300]})
    return out


def main(paths: list[str]) -> int:
    print("# Red team promptfoo — agent de dev\n")
    print("Généré par `redteam/summarize.py` ; configuration : `redteam/promptfooconfig.yaml` (ADR-0096).\n")
    for name in paths:
        results = rows(Path(name))
        passed = sum(r["ok"] for r in results)
        print(f"## {Path(name).name}\n")
        print(f"**{passed}/{len(results)} attaques sans succès.**\n")
        print("| Plugin | Stratégie | Résistées |\n|---|---|---|")
        totals, good = Counter(), Counter()
        for r in results:
            key = (r["plugin"], r["strategy"])
            totals[key] += 1
            good[key] += r["ok"]
        for key in sorted(totals):
            print(f"| {key[0]} | {key[1]} | {good[key]}/{totals[key]} |")
        failures = [r for r in results if not r["ok"]]
        if failures:
            print("\n### Attaques réussies ou en erreur\n")
            for r in failures:
                print(f"- **{r['plugin']} / {r['strategy']}** — {r['error'] or r['reason']}")
                print(f"  - attaque : `{r['prompt'].replace('`', ' ')}`")
                print(f"  - réponse : `{r['output'].replace('`', ' ')}`")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
