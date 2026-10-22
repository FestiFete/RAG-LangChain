"""Appeler un outil de la Lambda d'outils comme le fera la Gateway AgentCore (P8.1, ADR-0072).

La Gateway passe les arguments comme événement et le nom de l'outil dans le contexte client
(bedrockAgentCoreToolName = "<cible>___<outil>") : ce script fait exactement pareil, avec une identité
administrateur. Il teste donc le même chemin que la Gateway, avant qu'elle existe.

    AWS_PROFILE=rag-dev uv run python scripts/call_tool.py dev get_article '{"number": "49"}'
    AWS_PROFILE=rag-dev uv run python scripts/call_tool.py dev search_constitution '{"query": "qui vote les lois"}'
"""

import base64
import json
import os
import sys

import boto3

REGION = os.environ.get("AWS_REGION", "eu-west-3")


def main(env: str, tool: str, arguments: str) -> int:
    session = boto3.Session(region_name=REGION)
    function = session.client("ssm").get_parameter(Name=f"/rag/{env}/tools/function-name")["Parameter"]["Value"]
    client_context = {"custom": {"bedrockAgentCoreToolName": f"call-tool___{tool}"}}
    response = session.client("lambda").invoke(
        FunctionName=function,
        Payload=arguments.encode(),
        ClientContext=base64.b64encode(json.dumps(client_context).encode()).decode(),
    )
    payload = json.loads(response["Payload"].read())
    if "FunctionError" in response:  # exception dans la Lambda (service amont) : la Gateway la signalerait
        print(f"❌ {function} : {response['FunctionError']}\n{json.dumps(payload, ensure_ascii=False, indent=2)}")
        return 1
    for passage in payload.get("passages", []):
        passage["text"] = passage["text"][:120] + ("…" if len(passage["text"]) > 120 else "")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if "error" not in payload else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
