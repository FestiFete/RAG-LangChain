"""Point d'entrée AgentCore Runtime (P8.5b, ADR-0079) : le contrat HTTP du service, par le SDK bedrock-agentcore.

    GET  /ping          →  200 {"status": "Healthy" | "HealthyBusy"}   (le SDK répond seul, même pendant un calcul)
    POST /invocations   {"question": "..."}  →  200 {"answer", "sources", "request_id"}
                                             →  400, 503 + Retry-After, 500 {"error", "request_id"} (ADR-0064)

Port 8080, ARM64. Le Runtime transmet l'identifiant de requête et l'identifiant de session dans les en-têtes
X-Amzn-Bedrock-AgentCore-Runtime-Request-Id et -Session-Id ; le SDK les range dans BedrockAgentCoreContext.
Le cœur (valider, appeler l'agent, classer les erreurs) est celui de la Lambda : rag_app.handler.answer.

Local, sans conteneur :
    uv run --group runtime python -m rag_app.runtime
    curl -s localhost:8080/invocations -H 'content-type: application/json' -d '{"question": "Que dit l article 89 ?"}'
"""

import logging

from bedrock_agentcore.runtime import BedrockAgentCoreApp, BedrockAgentCoreContext
from starlette.responses import JSONResponse

from rag_app.handler import answer, configure_local_logging

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload) -> JSONResponse:
    """Synchrone : le SDK l'exécute dans un pool de threads, /ping reste servi pendant le calcul."""
    request_id = BedrockAgentCoreContext.get_request_id() or "runtime"
    question = payload.get("question") if isinstance(payload, dict) else None
    status, body, headers = answer(question, request_id)
    return JSONResponse(body, status_code=status, headers={"cache-control": "no-store", **headers})


if __name__ == "__main__":
    configure_local_logging()  # journaux JSON sur la sortie d'erreur : le Runtime les envoie à CloudWatch
    # Le SDK a son propre gestionnaire (JSON, avec requestId) : sans cela, chaque ligne sortirait deux fois.
    logging.getLogger("bedrock_agentcore").propagate = False
    app.run(port=8080)
