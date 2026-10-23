"""Point d'entrée AgentCore Runtime (P8.5b, ADR-0079) : le contrat HTTP du service, par le SDK bedrock-agentcore.

    GET  /ping          →  200 {"status": "Healthy" | "HealthyBusy"}   (le SDK répond seul, même pendant un calcul)
    POST /invocations   {"question": "..."}  →  200 {"status": 200, "answer", "sources", "request_id"}
                                             →  200 {"status": 400 | 503 | 500, "error", "request_id"[, "retry_after"]}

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

from bedrock_agentcore.runtime import BedrockAgentCoreApp, BedrockAgentCoreContext

from rag_app.handler import answer, configure_local_logging

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload) -> dict:
    """Synchrone : le SDK l'exécute dans un pool de threads, /ping reste servi pendant le calcul."""
    request_id = BedrockAgentCoreContext.get_request_id() or "runtime"
    question = payload.get("question") if isinstance(payload, dict) else None
    status, body, headers = answer(question, request_id)
    envelope = {"status": status, **body}
    if "retry-after" in headers:
        envelope["retry_after"] = int(headers["retry-after"])
    return envelope  # le SDK le sérialise en JSON, HTTP 200


if __name__ == "__main__":
    configure_local_logging()  # journaux JSON sur la sortie d'erreur : le Runtime les envoie à CloudWatch
    # Le SDK a son propre gestionnaire (JSON, avec requestId) : sans cela, chaque ligne sortirait deux fois.
    logging.getLogger("bedrock_agentcore").propagate = False
    app.run(port=8080)
