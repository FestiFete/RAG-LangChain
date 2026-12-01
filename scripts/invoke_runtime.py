"""Poser une question à l'agent sur AgentCore Runtime, comme le fera le BFF (P8.5c, ADR-0080).

InvokeAgentRuntime (SigV4, identité courante) → endpoint « live » → une microVM par session → POST /invocations.
Le script affiche ce que le Runtime renvoie, tel quel : code, corps, ou erreur (avec son type).

    AWS_PROFILE=rag-dev uv run python scripts/invoke_runtime.py dev "Que dit l'article 89 ?"
    AWS_PROFILE=rag-dev uv run python scripts/invoke_runtime.py dev "Et l'article 16 ?" --session <id>   # même session
"""

import json
import os
import sys
import time
import uuid

import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "eu-west-3")


def main(env: str, question: str, session_id: str | None = None) -> int:
    session = boto3.Session(region_name=REGION)
    ssm = session.client("ssm")
    contract = {k: ssm.get_parameter(Name=f"/rag/{env}/agent/{k}")["Parameter"]["Value"]
                for k in ("runtime-arn", "endpoint-name")}
    # Une session = une microVM (et, en P8.7, une mémoire) : au moins 33 caractères.
    session_id = session_id or f"essai-{uuid.uuid4().hex}"
    print(f"🧭 {contract['runtime-arn'].split('/')[-1]} · endpoint {contract['endpoint-name']} · session {session_id}")
    started = time.monotonic()
    try:
        reply = session.client("bedrock-agentcore").invoke_agent_runtime(
            agentRuntimeArn=contract["runtime-arn"], qualifier=contract["endpoint-name"],
            runtimeSessionId=session_id, contentType="application/json", accept="application/json",
            payload=json.dumps({"question": question}).encode())
    except ClientError as error:
        meta = error.response.get("ResponseMetadata", {})
        print(f"🚫 {error.response['Error'].get('Code')} (HTTP {meta.get('HTTPStatusCode')}, "
              f"{time.monotonic() - started:.1f} s)\n{error.response['Error'].get('Message')}")
        return 1
    body = reply["response"].read().decode()
    try:  # l'enveloppe du Runtime (ADR-0081) : le vrai code est dans le corps, le transport est toujours 200
        status = json.loads(body).get("status")
    except (json.JSONDecodeError, AttributeError):
        status = None
    print(f"{'✅' if status == 200 else '⚠️ '} HTTP {reply.get('statusCode')}, enveloppe {status} "
          f"({reply.get('contentType')}, {time.monotonic() - started:.1f} s)")
    try:
        print(json.dumps(json.loads(body), ensure_ascii=False, indent=2))
    except json.JSONDecodeError:
        print(body)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    session_id = None
    if "--session" in args:
        position = args.index("--session")
        session_id = args[position + 1] if position + 1 < len(args) else None
        del args[position:position + 2]
    if len(args) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*args, session_id=session_id))
