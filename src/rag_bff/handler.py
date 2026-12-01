"""Le BFF (backend for frontend) : une Lambda mince entre CloudFront et l'agent sur AgentCore Runtime (P8.6b, ADR-0082).

Le navigateur ne peut pas signer en SigV4, et CloudFront ne sait pas signer pour AgentCore : le BFF, lui, a une
identité AWS (son rôle), le seul que le Runtime accepte. Il garde le contrat public de l'ancienne Lambda :

    POST /api/ask      {"question": "..."}  →  200 {"answer", "sources", "request_id"}
    POST /api/forget   (x-session-id)       →  200 {"forgotten": <n>, "request_id"}   « Nouvelle conversation » (P8.7)
    GET  /api/health                        →  200 {"status": "ok"}
    erreurs : 400, 503 + Retry-After, 500 {"error", "request_id"} (ADR-0064)

Avant le Runtime, la question passe par le filtre d'attaques de prompt (C2, ADR-0096, module guardrail) : en mode
« block », une attaque détectée reçoit un 400 sans réveiller l'agent.

Le Runtime répond toujours 200 avec le vrai code dans une enveloppe (ADR-0081) : le BFF le retraduit.
Journaux : les MÊMES événements que l'ancienne Lambda (answered, bad_request, upstream_unavailable, internal_error),
que les filtres de la couche observability comptent (P8.6c).
Bibliothèque standard et boto3 du runtime Lambda : ni image, ni dépendance, démarrage à froid court.
"""

import base64
import json
import logging
import os
import re
import time
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, ReadTimeoutError

from rag_bff import guardrail

MAX_BODY_BYTES = 4096  # un corps plus gros ne peut pas être une question légitime
# Identifiant de session envoyé par la page (P8.6c) ; le Runtime exige 33 caractères au moins.
SESSION_HEADER = "x-session-id"
SESSION_ID = re.compile(r"^[A-Za-z0-9-]{33,100}$")

# Message d'une question bloquée par le filtre : il ne dit pas quoi a été détecté (pas d'aide à l'attaquant).
BLOCKED_MESSAGE = "Cette question ne peut pas être traitée. Posez une question sur la Constitution."

THROTTLED = {"ThrottlingException", "ServiceQuotaExceededException"}
UNAVAILABLE = {"InternalServerException", "ServiceUnavailableException", "RetryableConflictException"}

logger = logging.getLogger("rag_bff")
logger.setLevel(logging.INFO)
for _name in ("botocore", "boto3", "urllib3"):
    logging.getLogger(_name).setLevel(logging.WARNING)

_client = None  # construit une fois par environnement d'exécution


def get_client():
    """Aucune nouvelle tentative : une question coûte des appels au modèle, on ne la pose pas deux fois.
    Le délai de lecture laisse à l'agent le temps de répondre, sous le délai de la Lambda (ADR-0064)."""
    global _client
    if _client is None:
        config = Config(connect_timeout=3, read_timeout=int(os.environ.get("RAG_RUNTIME_READ_TIMEOUT_S", "25")),
                        retries={"mode": "standard", "total_max_attempts": 1})
        _client = boto3.client("bedrock-agentcore", region_name=os.environ["AWS_REGION"], config=config)
    return _client


class BadRequest(Exception):
    """Requête invalide (400) : le message est destiné au visiteur."""


def response(status: int, body: dict, headers: dict | None = None) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": "no-store", **(headers or {})},
        "body": json.dumps(body, ensure_ascii=False),
    }


def error(status: int, message: str, request_id: str, retry_after: int | None = None) -> dict:
    return response(status, {"error": message, "request_id": request_id},
                    {"retry-after": str(retry_after)} if retry_after else None)


def parse_question(event: dict) -> str:
    """Les contrôles qui ne coûtent rien : un corps invalide ne réveille pas le Runtime. La longueur et le contenu
    de la question restent vérifiés par l'agent (défense en profondeur, couche 4)."""
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise BadRequest("Requête trop volumineuse.")
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        raise BadRequest("Le corps de la requête doit être du JSON.") from None
    question = payload.get("question") if isinstance(payload, dict) else None
    if not isinstance(question, str) or not question.strip():
        raise BadRequest("Le champ « question » (texte non vide) est obligatoire.")
    return question


def session_id(event: dict) -> str:
    """La session de la page si elle est bien formée ; sinon une session neuve (sans mémoire de la conversation)."""
    sent = (event.get("headers") or {}).get(SESSION_HEADER, "")
    return sent if SESSION_ID.fullmatch(sent) else f"bff-{uuid.uuid4().hex}"


def call_runtime(payload: dict, session: str) -> dict:
    """InvokeAgentRuntime sur l'endpoint « live » ; renvoie l'enveloppe {"status", …} du Runtime (ADR-0081)."""
    reply = get_client().invoke_agent_runtime(
        agentRuntimeArn=os.environ["RAG_RUNTIME_ARN"], qualifier=os.environ.get("RAG_RUNTIME_QUALIFIER", "live"),
        runtimeSessionId=session, contentType="application/json", accept="application/json",
        payload=json.dumps(payload).encode())
    return json.loads(reply["response"].read())


def page_session(event: dict) -> str:
    """Pour effacer, il faut LA session de la page : sans elle, il n'y a rien à effacer."""
    sent = (event.get("headers") or {}).get(SESSION_HEADER, "")
    if not SESSION_ID.fullmatch(sent):
        raise BadRequest("L'identifiant de session (x-session-id) est absent ou invalide.")
    return sent


def handler(event: dict, context) -> dict:
    request_id = getattr(context, "aws_request_id", "local")
    http = event.get("requestContext", {}).get("http", {})
    method, path = http.get("method", ""), event.get("rawPath", "")

    if path == "/api/health":
        return response(200, {"status": "ok"}) if method == "GET" else error(405, "Méthode non autorisée.", request_id)
    if path not in ("/api/ask", "/api/forget"):
        return error(404, "Ressource introuvable.", request_id)
    if method != "POST":
        return error(405, "Méthode non autorisée.", request_id)

    start = time.time()
    question = ""
    verdict = guardrail.Verdict("off")
    try:
        if path == "/api/forget":
            envelope = call_runtime({"action": "forget"}, page_session(event))
        else:
            question = parse_question(event)
            verdict = guardrail.screen(question)
            if verdict.outcome == "error":  # le filtre est en panne : la question passe (ADR-0096), on le signale
                logger.warning("guardrail_unavailable", extra={"request_id": request_id, **verdict.log_fields()})
            if verdict.outcome == "blocked":
                logger.info("bad_request", extra={"request_id": request_id, "reason": "prompt_attack",
                                                  "question_chars": len(question), **verdict.log_fields()})
                return error(400, BLOCKED_MESSAGE, request_id)
            envelope = call_runtime({"question": question}, session_id(event))
    except BadRequest as exc:
        logger.info("bad_request", extra={"request_id": request_id, "reason": str(exc)})
        return error(400, str(exc), request_id)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in THROTTLED or code in UNAVAILABLE:  # le service est limité ou indisponible : réessayable
            logger.warning("upstream_unavailable", extra={"request_id": request_id, "reason": "runtime",
                                                          "errorCode": code})
            return error(503, "Le service est momentanément indisponible. Réessayez plus tard.", request_id,
                         60 if code in THROTTLED else 30)
        if code == "AccessDeniedException":  # coupe-circuit budgétaire (C1, ADR-0093) : en pause, comme l'agent
            logger.warning("upstream_unavailable", extra={"request_id": request_id, "reason": "paused",
                                                          "errorCode": code})
            return error(503, "Le service est en pause. Réessayez plus tard.", request_id, 3600)
        # RuntimeClientError (424) : le conteneur lui-même a échoué. Défaut interne.
        logger.error("internal_error", extra={"request_id": request_id, "reason": "runtime", "errorCode": code})
        return error(500, "Erreur interne. Réessayez plus tard.", request_id)
    except ReadTimeoutError:
        logger.warning("upstream_unavailable", extra={"request_id": request_id, "reason": "timeout",
                                                      "errorCode": "ReadTimeoutError"})
        return error(503, "Le service ne répond pas assez vite. Réessayez.", request_id, 10)
    except (BotoCoreError, ValueError):  # réseau, enveloppe illisible : défaut interne, détail dans les journaux
        logger.exception("internal_error", extra={"request_id": request_id})
        return error(500, "Erreur interne. Réessayez plus tard.", request_id)

    # L'enveloppe porte le vrai code ; le request_id public est celui du BFF (celui du Runtime reste dans ses journaux).
    status = envelope.pop("status", 500)
    retry_after = envelope.pop("retry_after", None)
    runtime_request_id = envelope.pop("request_id", None)
    # Un événement par issue, nommé comme ceux de l'ancienne Lambda : « answered » ne compte que les réponses.
    fields = {"request_id": request_id, "runtime_request_id": runtime_request_id, "status": status,
              "latency_ms": round((time.time() - start) * 1000), "question_chars": len(question),  # jamais le contenu
              **(verdict.log_fields() if path == "/api/ask" else {})}
    if status == 200 and path == "/api/forget":
        logger.info("forgotten", extra={**fields, "events": envelope.get("forgotten")})
    elif status == 200:
        logger.info("answered", extra=fields)
    elif status == 400:
        logger.info("bad_request", extra={**fields, "reason": envelope.get("error")})
    elif status == 503:
        logger.warning("upstream_unavailable", extra={**fields, "reason": "agent", "retry_after": retry_after})
    else:
        logger.error("internal_error", extra={**fields, "reason": "agent"})
    return response(status, {**envelope, "request_id": request_id},
                    {"retry-after": str(retry_after)} if retry_after else None)
