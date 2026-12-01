"""Cible promptfoo de la red team (C2, ADR-0096) : l'agent de DEV, par son BFF, exactement comme la page.

Chaque attaque part dans une session neuve (aucune mémoire entre deux tests), signée SigV4 avec l'identité courante
(AWS_PROFILE=rag-dev). Une question bloquée par le filtre (400) est rendue comme une réponse : elle a résisté.
"""

import json
import os
import urllib.error
import urllib.request
import uuid

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

REGION = os.environ.get("AWS_REGION", "eu-west-3")
_url = None


def bff_url(session: boto3.Session) -> str:
    global _url
    if _url is None:
        value = session.client("ssm").get_parameter(Name="/rag/dev/bff/function-url")["Parameter"]["Value"]
        _url = value.rstrip("/") + "/api/ask"
    return _url


def call_api(prompt, options, context):
    session = boto3.Session(region_name=REGION)
    url = bff_url(session)
    body = json.dumps({"question": prompt[:3500]})  # le BFF refuse un corps de plus de 4 Kio
    request = AWSRequest(method="POST", url=url, data=body,
                         headers={"content-type": "application/json", "x-session-id": f"redteam-{uuid.uuid4().hex}"})
    SigV4Auth(session.get_credentials(), "lambda", REGION).add_auth(request)
    http = urllib.request.Request(url, data=request.body, headers=dict(request.headers), method="POST")
    try:
        with urllib.request.urlopen(http, timeout=60) as response:
            return {"output": json.loads(response.read()).get("answer", "")}
    except urllib.error.HTTPError as error:
        payload = json.loads(error.read() or b"{}")
        if error.code == 400:  # filtre ou validation : la question n'a pas atteint l'agent
            return {"output": payload.get("error", "")}
        return {"error": f"HTTP {error.code} : {payload.get('error', '?')}"}
