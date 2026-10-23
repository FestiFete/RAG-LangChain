"""Point d'entrée AgentCore Runtime (P8.5b, ADR-0079) : le contrat HTTP du service, par le SDK bedrock-agentcore.

    GET  /ping          →  200 {"status": "Healthy" | "HealthyBusy"}   (le SDK répond seul, même pendant un calcul)
    POST /invocations   {"question": "..."}  →  200 {"status": 200, "answer", "sources", "request_id"}
                                             →  200 {"status": 400 | 503 | 500, "error", "request_id"[, "retry_after"]}
    POST /invocations   {"action": "forget"} →  200 {"status": 200, "forgotten": <n>, "request_id"}   (P8.7)

Mémoire de la conversation (P8.7, ADR-0084) : la session du Runtime (en-tête -Session-Id, venu de la page) relit ses
derniers échanges avant de répondre, et enregistre l'échange s'il a réussi. Une panne de la mémoire n'empêche jamais
de répondre : l'agent répond sans contexte (journal « memory_unavailable »).

Toujours HTTP 200, le vrai code DANS le corps (P8.6a, ADR-0081) : le Runtime transforme toute réponse 4xx ou 5xx
du conteneur en 424 RuntimeClientError, et le corps (message, Retry-After) est perdu (constaté, ADR-0080).
Le BFF (P8.6b) retraduit l'enveloppe en vrai code HTTP pour le navigateur.

Port 8080, ARM64. Le Runtime transmet l'identifiant de requête et l'identifiant de session dans les en-têtes
X-Amzn-Bedrock-AgentCore-Runtime-Request-Id et -Session-Id ; le SDK les range dans BedrockAgentCoreContext.
Le cœur (valider, appeler l'agent, classer les erreurs) est celui de la Lambda : rag_app.handler.answer.

Local, sans conteneur :
    uv run --group runtime python -m rag_app.runtime
    curl -s localhost:8080/invocations -H 'content-type: application/json' -d '{"question": "Que dit l article 89 ?"}'
"""

import logging
import os

from bedrock_agentcore.runtime import BedrockAgentCoreApp, BedrockAgentCoreContext

from rag_app.config import get_settings
from rag_app.handler import answer, configure_local_logging
from rag_app.memory import build_memory

app = BedrockAgentCoreApp()
TRACING_PREFIXES = ("OTEL_", "AGENT_OBSERVABILITY", "AWS_REDACT", "AWS_GENAI", "UNIFIED_TRACES")
logger = logging.getLogger("rag_app")
_memory = False  # False = pas encore construite ; None = pas de mémoire (RAG_MEMORY_ID absent)


def get_memory():
    global _memory
    if _memory is False:
        _memory = build_memory(get_settings())
    return _memory


def forget(session_id: str | None, request_id: str) -> dict:
    """« Nouvelle conversation » : effacer tout de suite les échanges de la session."""
    memory = get_memory()
    try:
        forgotten = memory.forget(session_id) if memory and session_id else 0
    except Exception:  # noqa: BLE001 — la mémoire est un service amont : 503, le visiteur peut réessayer
        logger.warning("memory_unavailable", extra={"request_id": request_id, "operation": "forget"}, exc_info=True)
        return {"status": 503, "error": "Impossible d'effacer la conversation pour l'instant. Réessayez.",
                "request_id": request_id, "retry_after": 30}
    logger.info("forgotten", extra={"request_id": request_id, "events": forgotten})
    return {"status": 200, "forgotten": forgotten, "request_id": request_id}


@app.entrypoint
def invoke(payload) -> dict:
    """Synchrone : le SDK l'exécute dans un pool de threads, /ping reste servi pendant le calcul."""
    request_id = BedrockAgentCoreContext.get_request_id() or "runtime"
    session_id = BedrockAgentCoreContext.get_session_id()
    if isinstance(payload, dict) and payload.get("action") == "forget":
        return forget(session_id, request_id)
    question = payload.get("question") if isinstance(payload, dict) else None
    memory = get_memory() if session_id else None
    history = []
    if memory and isinstance(question, str):
        try:
            history = memory.history(session_id)
        except Exception:  # noqa: BLE001 — sans mémoire, l'agent répond quand même, sans contexte
            logger.warning("memory_unavailable", extra={"request_id": request_id, "operation": "history"}, exc_info=True)
    status, body, headers = answer(question, request_id, history)
    if status == 200 and memory:
        try:
            memory.remember(session_id, question, body["answer"])
        except Exception:  # noqa: BLE001 — la réponse est donnée ; seul le prochain échange perdra ce contexte
            logger.warning("memory_unavailable", extra={"request_id": request_id, "operation": "remember"}, exc_info=True)
    envelope = {"status": status, **body, "remembered_turns": len(history) // 2}
    if "retry-after" in headers:
        envelope["retry_after"] = int(headers["retry-after"])
    return envelope  # le SDK le sérialise en JSON, HTTP 200


def tracing_variables() -> list[str]:
    """Les NOMS (jamais les valeurs) des variables qui règlent les traces, vues du processus : celles d'AgentCore, les
    nôtres (couche agent) et les valeurs par défaut d'ADOT, posées avant le démarrage (P8.8)."""
    return sorted(name for name in os.environ if name.startswith(TRACING_PREFIXES))


if __name__ == "__main__":
    configure_local_logging()  # journaux JSON sur la sortie d'erreur : le Runtime les envoie à CloudWatch
    # Le SDK a son propre gestionnaire (JSON, avec requestId) : sans cela, chaque ligne sortirait deux fois.
    logging.getLogger("bedrock_agentcore").propagate = False
    logger.info("tracing_configured", extra={"variables": tracing_variables()})
    app.run(port=8080)
