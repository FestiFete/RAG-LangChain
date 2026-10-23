"""Appeler le BFF par sa Function URL, signé SigV4, comme le fera CloudFront (P8.6b, ADR-0082).

La Function URL est en AWS_IAM : seul un appel signé passe. Ici, c'est l'identité courante (l'administrateur) qui
signe ; après la bascule (P8.6c), ce sera CloudFront (OAC). Le BFF, lui, appelle le Runtime avec SON rôle.

    AWS_PROFILE=rag-dev uv run python scripts/call_bff.py dev "Que dit l'article 89 ?"
    AWS_PROFILE=rag-dev uv run python scripts/call_bff.py dev "Et le 16 ?" --session <id>   # même session
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

REGION = os.environ.get("AWS_REGION", "eu-west-3")


def main(env: str, question: str, session_id: str | None = None) -> int:
    session = boto3.Session(region_name=REGION)
    url = session.client("ssm").get_parameter(Name=f"/rag/{env}/bff/function-url")["Parameter"]["Value"]
    url = url.rstrip("/") + "/api/ask"
    headers = {"Content-Type": "application/json", **({"X-Session-Id": session_id} if session_id else {})}
    request = AWSRequest(method="POST", url=url, data=json.dumps({"question": question}), headers=headers)
    SigV4Auth(session.get_credentials(), "lambda", REGION).add_auth(request)  # service « lambda » : Function URL
    http = urllib.request.Request(url, data=request.body, headers=dict(request.headers), method="POST")
    started = time.monotonic()
    try:
        with urllib.request.urlopen(http, timeout=60) as response:
            status, retry_after, body = response.status, response.headers.get("Retry-After"), response.read().decode()
    except urllib.error.HTTPError as error:  # 4xx, 5xx : le corps porte le message du BFF
        status, retry_after, body = error.code, error.headers.get("Retry-After"), error.read().decode()
    print(f"{'✅' if status == 200 else '⚠️ '} HTTP {status}"
          f"{f', Retry-After: {retry_after}' if retry_after else ''} ({time.monotonic() - started:.1f} s)")
    try:
        print(json.dumps(json.loads(body), ensure_ascii=False, indent=2))
    except json.JSONDecodeError:
        print(body)
    return 0 if status == 200 else 1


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
