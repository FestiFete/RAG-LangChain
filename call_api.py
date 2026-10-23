"""P3.5 — Appel SIGNÉ (SigV4) de la Function URL de la Lambda déployée.

La Function URL est en authentification IAM : une requête anonyme reçoit 403. On signe donc chaque requête
avec l'identité SSO locale (profil rag-dev), exactement comme le fera CloudFront (OAC) en P4.

Usage :
    AWS_PROFILE=rag-dev uv run python call_api.py "Que dit le 49.3 ?"
    AWS_PROFILE=rag-dev uv run python call_api.py --health
    AWS_PROFILE=rag-dev uv run python call_api.py --show-signature "Qui vote la loi ?"
    RAG_API_COMPONENT=bff AWS_PROFILE=rag-dev uv run python call_api.py "Que dit l'article 89 ?"   # AgentCore (P8.9)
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
ENVIRONMENT = os.environ.get("RAG_ENV", "dev")
# La fonction derrière /api/* : « api » (ancienne Lambda d'agent) ou « bff » (BFF devant AgentCore Runtime, P8.6) ;
# leurs contrats ont les mêmes clés (function-url, function-name).
COMPONENT = os.environ.get("RAG_API_COMPONENT", "api")


def function_url(session: boto3.Session) -> str:
    """L'adresse est lue dans le contrat SSM publié par la couche app (rien d'écrit en dur)."""
    ssm = session.client("ssm", region_name=REGION)
    return ssm.get_parameter(Name=f"/rag/{ENVIRONMENT}/{COMPONENT}/function-url")["Parameter"]["Value"].rstrip("/")


def signed_request(session: boto3.Session, method: str, url: str, body: bytes | None = None) -> AWSRequest:
    """Signature SigV4 : un condensé de la requête (méthode, chemin, en-têtes, empreinte du corps) signé avec
    une clé dérivée du secret, de la date, de la région et du service (« lambda »)."""
    request = AWSRequest(method=method, url=url, data=body, headers={"content-type": "application/json"})
    SigV4Auth(session.get_credentials().get_frozen_credentials(), "lambda", REGION).add_auth(request)
    return request


def call(session: boto3.Session, method: str, path: str, payload: dict | None = None,
         show_signature: bool = False) -> tuple[int, dict, float]:
    body = json.dumps(payload).encode() if payload is not None else None
    request = signed_request(session, method, function_url(session) + path, body)
    if show_signature:
        for name in ("X-Amz-Date", "X-Amz-Security-Token", "Authorization"):
            value = request.headers.get(name, "")
            print(f"  {name}: {value[:60]}{'…' if len(value) > 60 else ''}")  # tronqué : jamais le jeton entier
    start = time.time()
    http = urllib.request.Request(request.url, data=body, headers=dict(request.headers), method=method)
    try:
        with urllib.request.urlopen(http, timeout=60) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:  # 4xx / 5xx : le corps contient le message d'erreur
        status, raw = error.code, error.read()
    return status, json.loads(raw or b"{}"), time.time() - start


def ask(session: boto3.Session, question: str) -> tuple[int, dict, float]:
    return call(session, "POST", "/api/ask", {"question": question})


def invoke(session: boto3.Session, question: str, qualifier: str) -> tuple[int, dict, float]:
    """Appel DIRECT d'une version précise (P7.4, ADR-0065), sans passer par la Function URL : on évalue une
    version candidate AVANT qu'elle soit servie. L'événement a le format d'une Function URL (2.0)."""
    from rag_app.handler import make_event

    ssm = session.client("ssm", region_name=REGION)
    name = ssm.get_parameter(Name=f"/rag/{ENVIRONMENT}/api/function-name")["Parameter"]["Value"]
    start = time.time()
    result = session.client("lambda", region_name=REGION).invoke(
        FunctionName=name, Qualifier=qualifier,
        Payload=json.dumps(make_event("POST", "/api/ask", {"question": question})).encode(),
    )
    payload = json.loads(result["Payload"].read() or b"{}")
    if "FunctionError" in result:  # exception non interceptée par le gestionnaire
        return 500, {"error": payload.get("errorType", "FunctionError")}, time.time() - start
    return payload["statusCode"], json.loads(payload.get("body") or "{}"), time.time() - start


if __name__ == "__main__":
    session = boto3.Session()
    args = sys.argv[1:]
    if args[:1] == ["--health"]:
        status, body, duration = call(session, "GET", "/api/health")
    else:
        show = args[:1] == ["--show-signature"]
        question = " ".join(args[1:] if show else args) or "Que dit le 49.3 ?"
        status, body, duration = call(session, "POST", "/api/ask", {"question": question}, show_signature=show)
    print(f"HTTP {status} en {duration:.1f} s")
    print(json.dumps(body, ensure_ascii=False, indent=2))
