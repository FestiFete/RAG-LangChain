"""Point d'entrée Lambda des outils, au format d'une cible Lambda de la Gateway AgentCore (P8.1, ADR-0072).

La Gateway passe les ARGUMENTS de l'outil comme événement ({"number": "49"}), et le NOM de l'outil dans le
contexte client : context.client_context.custom["bedrockAgentCoreToolName"] = "<cible>___<outil>".
Un appel direct (scripts/call_tool.py) passe le même contexte client : un seul chemin, testé avant la Gateway.

Réponses :
    {"passages": [...]}                      résultat (éventuellement vide, avec un « message » pour l'agent)
    {"error": "..."}                         arguments refusés ou outil inconnu : l'agent peut corriger son appel
    exception                                défaut d'un service amont (Bedrock, S3 Vectors) : la Gateway le signale
"""

import logging
import os
import time

import boto3
from botocore.config import Config

from rag_tools.tools import InvalidArguments, Tools, VectorIndex

TOOL_NAME_DELIMITER = "___"

logger = logging.getLogger("rag_tools")
logger.setLevel(logging.INFO)
for _name in ("botocore", "boto3", "urllib3"):
    logging.getLogger(_name).setLevel(logging.WARNING)

_tools = None  # construit une fois par environnement d'exécution


def get_tools() -> Tools:
    global _tools
    if _tools is None:
        # Délais courts et tentatives bornées, comme l'agent (ADR-0064) : un appel bloqué échoue vite.
        config = Config(connect_timeout=3, read_timeout=10, retries={"mode": "standard", "total_max_attempts": 2})
        region = os.environ["AWS_REGION"]
        _tools = Tools(
            s3vectors=boto3.client("s3vectors", region_name=region, config=config),
            bedrock=boto3.client("bedrock-runtime", region_name=region, config=config),
            index=VectorIndex(os.environ["RAG_S3_VECTOR_BUCKET"], os.environ["RAG_S3_VECTOR_INDEX"]),
            embedding_model=os.environ["RAG_EMBEDDING_MODEL"],
            k=int(os.environ.get("RAG_RETRIEVAL_K", "4")),
        )
    return _tools


def tool_name(context) -> str:
    """« rag-tools___get_article » → « get_article » ; absent → chaîne vide."""
    custom = getattr(getattr(context, "client_context", None), "custom", None) or {}
    return str(custom.get("bedrockAgentCoreToolName", "")).split(TOOL_NAME_DELIMITER, 1)[-1]


def handler(event, context) -> dict:
    start, name = time.time(), tool_name(context)
    args = event if isinstance(event, dict) else {}
    tools = get_tools()
    calls = {
        "get_article": lambda: tools.get_article(args.get("number")),
        "search_constitution": lambda: tools.search_constitution(args.get("query")),
    }
    if name not in calls:
        logger.warning("unknown_tool", extra={"tool": name[:64]})
        return {"error": f"Outil inconnu : '{name[:64]}'. Outils disponibles : {', '.join(calls)}."}
    try:
        result = calls[name]()
    except InvalidArguments as exc:
        logger.warning("invalid_arguments", extra={"tool": name, "reason": str(exc)})
        return {"error": str(exc)}
    # Ni la requête ni le texte : seulement l'outil, le nombre d'extraits et la durée (confidentialité).
    logger.info("tool_called", extra={"tool": name, "passages": len(result["passages"]),
                                      "latency_ms": round((time.time() - start) * 1000)})
    return result
