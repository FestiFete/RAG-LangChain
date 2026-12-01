"""Appel SIGNÉ (SigV4) de la Function URL du BFF déployé (P3.5, puis ADR-0089).

La Function URL est en authentification IAM : une requête anonyme reçoit 403. On signe donc chaque requête
avec l'identité SSO locale (profil rag-dev), exactement comme le fait CloudFront (OAC).

Usage :
    AWS_PROFILE=rag-dev uv run python call_api.py "Que dit le 49.3 ?"
    AWS_PROFILE=rag-dev uv run python call_api.py --health
    AWS_PROFILE=rag-dev uv run python call_api.py --show-signature "Qui vote la loi ?"
    RAG_ENV=prod AWS_PROFILE=rag-dev uv run python call_api.py "Que dit l'article 89 ?"

Version CANDIDATE (C3, ADR-0098) : avec RAG_EVAL_QUALIFIER=DEFAULT, la question va directement au Runtime, sur
l'endpoint DEFAULT (la dernière version), sans passer par le BFF ni par « live ». Seul le rôle de déploiement de
la CI y a droit, en dev (politique de ressource du Runtime) : c'est l'évaluation avant la bascule de « live ».
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

REGION = os.environ.get("AWS_REGION", "eu-west-3")
ENVIRONMENT = os.environ.get("RAG_ENV", "dev")
# La fonction derrière /api/* : le BFF devant AgentCore Runtime (P8.6, ADR-0083 ; l'ancienne Lambda « api » est
# retirée, ADR-0089).
COMPONENT = "bff"
EVAL_QUALIFIER = os.environ.get("RAG_EVAL_QUALIFIER")  # endpoint du Runtime à évaluer directement (C3)


def function_url(session: boto3.Session) -> str:
    """L'adresse est lue dans le contrat SSM publié par la couche bff (rien d'écrit en dur)."""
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


def ask_runtime(session: boto3.Session, question: str, qualifier: str) -> tuple[int, dict, float]:
    """InvokeAgentRuntime sur un endpoint précis, dans une session neuve ; l'enveloppe du Runtime porte le vrai
    code (ADR-0081), rendu comme le ferait le BFF : (statut, corps sans « status », durée)."""
    ssm = session.client("ssm", region_name=REGION)
    arn = ssm.get_parameter(Name=f"/rag/{ENVIRONMENT}/agent/runtime-arn")["Parameter"]["Value"]
    client = session.client("bedrock-agentcore", region_name=REGION)
    start = time.time()
    reply = client.invoke_agent_runtime(
        agentRuntimeArn=arn, qualifier=qualifier, runtimeSessionId=f"eval-{uuid.uuid4().hex}",
        contentType="application/json", accept="application/json",
        payload=json.dumps({"question": question}).encode())
    envelope = json.loads(reply["response"].read())
    return envelope.pop("status", 500), envelope, time.time() - start


def ask(session: boto3.Session, question: str) -> tuple[int, dict, float]:
    if EVAL_QUALIFIER:
        return ask_runtime(session, question, EVAL_QUALIFIER)
    return call(session, "POST", "/api/ask", {"question": question})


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
