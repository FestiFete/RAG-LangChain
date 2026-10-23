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
from itertools import count

import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

REGION = os.environ.get("AWS_REGION", "eu-west-3")
PROTOCOL_VERSION = "2025-06-18"
TOOL_NAME_DELIMITER = "___"  # la Gateway nomme les outils « <cible>___<outil> »


class McpError(RuntimeError):
    """Une erreur JSON-RPC renvoyée par la Gateway, avec le code HTTP qui la portait."""

    def __init__(self, method: str, error: dict, status: int):
        super().__init__(f"{method} : {error}")
        self.code, self.message, self.status = error.get("code"), error.get("message", ""), status


class Gateway:
    def __init__(self, session: boto3.Session | None, url: str):
        self._credentials = session.get_credentials() if session else None  # None : requête non signée
        self._url, self._ids, self._session_id = url, count(1), None

    def rpc(self, method: str, params: dict | None = None) -> dict:
        message = {"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params or {}}
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        request = AWSRequest(method="POST", url=self._url, data=json.dumps(message), headers=headers)
        if self._credentials:
            SigV4Auth(self._credentials, "bedrock-agentcore", REGION).add_auth(request)  # signe corps et en-têtes
        http = urllib.request.Request(self._url, data=request.body, headers=dict(request.headers), method="POST")
        with urllib.request.urlopen(http, timeout=30) as response:  # une erreur HTTP lève HTTPError (403 : IAM)
            self._session_id = response.headers.get("Mcp-Session-Id", self._session_id)
            reply = parse(response.headers.get("Content-Type", ""), response.read().decode())
            status = response.status
        if "error" in reply:
            raise McpError(method, reply["error"], status)
        return reply["result"]


def parse(content_type: str, body: str) -> dict:
    """Réponse JSON, ou flux SSE (« data: {...} ») : MCP autorise les deux."""
    if content_type.startswith("text/event-stream"):
        return json.loads([line[5:].strip() for line in body.splitlines() if line.startswith("data:")][-1])
    return json.loads(body)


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
        return talk(Gateway(caller, url), what, arguments)
    except urllib.error.HTTPError as error:  # 401 : pas identifié ; 403 : identifié, mais refusé (IAM, ressource)
        print(f"🚫 HTTP {error.code} {error.reason}\n{error.read().decode()[:300]}")
        return 1


def talk(gateway: Gateway, what: str, arguments: str) -> int:
    server = gateway.rpc("initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                        "clientInfo": {"name": "call_gateway", "version": "1"}})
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
        denied = "policy enforcement" in error.message
        print(f"{'🛡️ ' if denied else '❌'} {names[0]} (HTTP {error.status}, JSON-RPC {error.code})\n{error.message}")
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
