"""Parler MCP à la Gateway AgentCore, signé SigV4, comme le fera l'agent (P8.2, ADR-0074).

MCP est du JSON-RPC 2.0 sur HTTP : « initialize » (présentations), puis « tools/list » (quels outils ?) et
« tools/call » (appelle-en un). La Gateway est en AWS_IAM : chaque requête est signée avec l'identité courante
(service « bedrock-agentcore »), qui doit avoir le droit bedrock-agentcore:InvokeGateway sur cette Gateway.

Depuis P8.3 (ADR-0075), la Gateway refuse tout le monde sauf le Runtime et, en dev, le rôle testeur :
« --as tester » endosse ce rôle ; « --as anonymous » envoie la requête sans signature (pour comparer les refus).

    AWS_PROFILE=rag-dev uv run python scripts/call_gateway.py dev tools/list --as tester
    AWS_PROFILE=rag-dev uv run python scripts/call_gateway.py dev get_article '{"number": "49"}' --as tester
    AWS_PROFILE=rag-dev uv run python scripts/call_gateway.py dev tools/list                  # admin : refusé
    AWS_PROFILE=rag-dev uv run python scripts/call_gateway.py dev tools/list --as anonymous   # sans signature
"""

import json
import os
import sys
import urllib.error
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # le client MCP de l'agent (P8.5a)

from rag_app.gateway import TOOL_NAME_DELIMITER, GatewayClient, McpError  # noqa: E402

REGION = os.environ.get("AWS_REGION", "eu-west-3")


def assume_tester(session: boto3.Session, env: str) -> boto3.Session:
    """L'identité courante (l'administrateur) endosse le rôle testeur publié par la couche gateway."""
    arn = session.client("ssm").get_parameter(Name=f"/rag/{env}/gateway/tester-role-arn")["Parameter"]["Value"]
    if arn == "-":
        sys.exit(f"❌ Pas de rôle testeur en {env} (tester_permission_set n'est pas défini)")
    creds = session.client("sts").assume_role(RoleArn=arn, RoleSessionName="call-gateway")["Credentials"]
    print(f"🎭 {arn.split('/')[-1]}")
    return boto3.Session(aws_access_key_id=creds["AccessKeyId"], aws_secret_access_key=creds["SecretAccessKey"],
                         aws_session_token=creds["SessionToken"], region_name=REGION)


def main(env: str, what: str, arguments: str = "{}", identity: str | None = None) -> int:
    session = boto3.Session(region_name=REGION)
    url = session.client("ssm").get_parameter(Name=f"/rag/{env}/gateway/gateway-url")["Parameter"]["Value"]
    caller = session  # l'identité courante : l'administrateur
    if identity == "tester":
        caller = assume_tester(session, env)
    elif identity == "anonymous":
        caller = None
    try:
        return talk(GatewayClient(url, caller.get_credentials() if caller else None, REGION), what, arguments)
    except urllib.error.HTTPError as error:  # 401 : pas identifié ; 403 : identifié, mais refusé (IAM, ressource)
        print(f"🚫 HTTP {error.code} {error.reason}\n{error.read().decode()[:300]}")
        return 1


def talk(gateway: GatewayClient, what: str, arguments: str) -> int:
    server = gateway.initialize()
    print(f"🔌 {server.get('serverInfo', {}).get('name', '?')} (MCP {server.get('protocolVersion')})")
    tools = gateway.rpc("tools/list")["tools"]
    if what == "tools/list":
        for tool in tools:
            print(f"- {tool['name']}({', '.join(tool['inputSchema'].get('properties', {}))}) : {tool['description'][:90]}…")
        return 0
    # « get_article » → « constitution___get_article » : le nom complet, tel que la Gateway l'expose.
    names = [t["name"] for t in tools if t["name"] == what or t["name"].endswith(TOOL_NAME_DELIMITER + what)]
    if not names:
        print(f"❌ Outil inconnu de la Gateway : {what}")
        return 1
    try:
        result = gateway.rpc("tools/call", {"name": names[0], "arguments": json.loads(arguments)})
    except McpError as error:  # la politique Cedar refuse AVANT la Lambda (P8.4) : erreur JSON-RPC, pas un résultat
        print(f"{'🛡️ ' if error.denied_by_policy else '❌'} {names[0]} (HTTP {error.status}, JSON-RPC {error.code})\n{error.message}")
        return 1
    refused = False
    for block in result.get("content", []):
        text = block.get("text", "")
        try:  # la Lambda renvoie du JSON : on l'affiche lisiblement, textes tronqués
            payload = json.loads(text)
            for passage in payload.get("passages", []):
                passage["text"] = passage["text"][:120] + ("…" if len(passage["text"]) > 120 else "")
            text = json.dumps(payload, ensure_ascii=False, indent=2)
        except (json.JSONDecodeError, AttributeError):
            pass
        # isError : l'outil a échoué (la Gateway masque le détail). {"error": …} : l'outil a refusé les arguments,
        # une réponse normale pour MCP, que l'agent lit pour corriger son appel.
        refused = refused or '"error"' in text
        print(f"{'❌' if result.get('isError') else '⚠️ ' if refused else '✅'} {names[0]}\n{text}")
    return 1 if result.get("isError") or refused else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    identity = None
    if "--as" in args:
        position = args.index("--as")
        identity = args[position + 1] if position + 1 < len(args) else ""
        del args[position:position + 2]
    if len(args) not in (2, 3) or identity not in (None, "tester", "anonymous"):
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*args, identity=identity))
