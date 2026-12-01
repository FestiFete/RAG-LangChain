"""Faire rédiger des politiques Cedar par AgentCore à partir d'une phrase en français (P8.4, ADR-0077).

AgentCore lit la description des outils de la Gateway, traduit le texte en Cedar et passe chaque proposition à
l'analyse automatique (valide ? trop large ? sans effet ?). Rien n'est créé dans le moteur : les propositions sont
seulement affichées, pour les comparer aux politiques écrites à la main (infra/layers/gateway/policies/), et
AgentCore les efface après 7 jours. Facturé à la rédaction (tokens du texte), une seule fois par appel.

    AWS_PROFILE=rag-dev uv run python scripts/generate_policy.py dev
    AWS_PROFILE=rag-dev uv run python scripts/generate_policy.py dev "Seul le rôle rag-dev-runtime peut chercher."
    AWS_PROFILE=rag-dev uv run python scripts/generate_policy.py dev --show <policyGenerationId>   # gratuit
"""

import json
import os
import sys
import time
from pathlib import Path

import boto3

REGION = os.environ.get("AWS_REGION", "eu-west-3")
ARTICLES = Path(__file__).resolve().parents[1] / "infra" / "layers" / "gateway" / "policies" / "articles.json"
POLL_S, TIMEOUT_S = 5, 300


def default_text(env: str) -> str:
    """Les deux politiques de la couche gateway, dites en français."""
    articles = ", ".join(json.loads(ARTICLES.read_text()))
    callers = f"rag-{env}-runtime et rag-{env}-gateway-tester"
    return (f"Seuls les rôles IAM {callers} peuvent appeler les outils de cette Gateway. "
            f"Ils peuvent appeler search_constitution avec n'importe quelle question. "
            f"Ils peuvent appeler get_article uniquement si le numéro d'article demandé est l'un de ceux-ci : {articles}. "
            f"Tout autre appel est refusé.")


def show(control, engine_id: str, generation_id: str) -> None:
    """Les propositions d'une génération : le fragment de texte, le Cedar, les constats de l'analyse automatique."""
    assets = control.list_policy_generation_assets(
        policyEngineId=engine_id, policyGenerationId=generation_id)["policyGenerationAssets"]
    for number, asset in enumerate(assets, 1):
        # « policy » : le langage d'AgentCore, sur-ensemble de Cedar ; c'est là que la génération écrit (constaté).
        definition = asset.get("definition", {})
        statement = (definition.get("policy") or definition.get("cedar") or {}).get("statement", "(pas de Cedar)")
        findings = ", ".join(f["type"] for f in asset.get("findings", [])) or "aucun constat"
        print(f"\n── Proposition {number} · {findings}")
        print(f"   « {asset.get('rawTextFragment', '')[:200]} »")
        print(statement)
        for finding in asset.get("findings", []):
            if finding.get("description"):
                print(f"   ↳ {finding['type']} : {finding['description']}")


def main(env: str, text: str | None = None, generation_id: str | None = None) -> int:
    session = boto3.Session(region_name=REGION)
    ssm, control = session.client("ssm"), session.client("bedrock-agentcore-control")
    contract = {k: ssm.get_parameter(Name=f"/rag/{env}/gateway/{k}")["Parameter"]["Value"]
                for k in ("policy-engine-id", "gateway-arn")}
    if generation_id:
        show(control, contract["policy-engine-id"], generation_id)
        return 0
    text = text or default_text(env)
    print(f"📝 {text[:300]}{'…' if len(text) > 300 else ''}\n")

    generation = control.start_policy_generation(
        policyEngineId=contract["policy-engine-id"], name=f"call_{int(time.time())}",
        resource={"arn": contract["gateway-arn"]}, content={"rawText": text})
    generation_id = generation["policyGenerationId"]
    started = time.monotonic()
    while (status := (state := control.get_policy_generation(
            policyEngineId=contract["policy-engine-id"], policyGenerationId=generation_id))["status"]) == "GENERATING":
        if time.monotonic() - started > TIMEOUT_S:
            print(f"⏱️  Toujours GENERATING après {TIMEOUT_S} s : {generation_id}")
            return 1
        time.sleep(POLL_S)
    print(f"⚙️  {generation_id} : {status} en {time.monotonic() - started:.0f} s")
    if status != "GENERATED":
        print(json.dumps(state.get("statusReasons", []), ensure_ascii=False, indent=2))
        return 1

    show(control, contract["policy-engine-id"], generation_id)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[1] == "--show":
        sys.exit(main(args[0], generation_id=args[2]))
    if len(args) not in (1, 2) or "--show" in args:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*args))
