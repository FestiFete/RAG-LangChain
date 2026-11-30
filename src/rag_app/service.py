"""Le cœur du service, indépendant de son hôte (ADR-0089) : valider la question, appeler l'agent, classer les erreurs.

Appelé par le Runtime AgentCore (rag_app.runtime) et, en local, par serve_web.py et evaluate.py. Il vivait dans
l'adaptateur de l'ancienne Lambda (rag_app.handler, constat d'audit MOD-F12) : il en est sorti avant son retrait.

Erreurs (ADR-0064) : 400 requête invalide, 503 + Retry-After service amont indisponible (Bedrock limité, lent,
en pause), 500 défaut interne (détail dans les journaux seulement).
"""

import json
import logging
import sys
import time

from rag_app.agent import Answer, ask, build_agent, local_tools
from rag_app.config import get_settings
from rag_app.errors import BadRequest, classify_upstream
from rag_app.providers import build_chat_model
from rag_app.store import build_store

logger = logging.getLogger("rag_app")
logger.setLevel(logging.INFO)
# Bibliothèques tierces : avertissements seulement. Au niveau INFO, langchain_aws journalise les métadonnées de
# chaque appel Bedrock : du bruit facturé à l'ingestion, et un risque si une bibliothèque journalisait du contenu.
for _name in ("langchain_aws", "botocore", "boto3", "urllib3", "httpx"):
    logging.getLogger(_name).setLevel(logging.WARNING)
_graph = None  # construit une seule fois par processus (réutilisé entre les requêtes)


def get_graph():
    """Le graphe (modèle, base, outils) est coûteux à construire : on le garde entre deux requêtes.
    Seul le premier appel d'un processus (le « démarrage à froid ») le construit."""
    global _graph
    if _graph is None:
        settings = get_settings()
        if settings.tools_source == "gateway":  # outils découverts dans la Gateway (P8.5a)
            from rag_app.gateway import build_gateway_client, gateway_tools

            tools = gateway_tools(build_gateway_client(settings))
        else:
            tools = local_tools(build_store(settings), settings)
        _graph = build_agent(build_chat_model(settings), tools, settings)
    return _graph


def log(event: str, **fields) -> None:
    """Journal structuré : les champs passés par `extra` deviennent des clés de premier niveau de l'objet JSON
    (ADR-0052), que Logs Insights découvre seul."""
    logger.info(event, extra=fields)


# Attributs propres à tout LogRecord : ce qui n'en fait pas partie vient de `extra`.
_RECORD_ATTRIBUTES = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    """Un objet JSON par ligne : niveau, message, champs `extra`."""

    def format(self, record: logging.LogRecord) -> str:
        fields = {k: v for k, v in vars(record).items() if k not in _RECORD_ATTRIBUTES}
        entry = {"level": record.levelname, "message": record.getMessage(), **fields}
        if record.exc_info:
            entry["errorType"] = record.exc_info[0].__name__
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_local_logging() -> None:
    """Journaux JSON sur la sortie d'erreur (Runtime, serve_web.py) : le Runtime les envoie à CloudWatch."""
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[stream], force=True)


def format_sources(result: Answer) -> list[dict]:
    """Sources sans doublon, dans l'ordre où l'agent les a reçues."""
    sources, seen = [], set()
    for doc in result.documents:
        key = (doc.metadata.get("texte"), doc.metadata.get("article"), doc.metadata.get("alineas"))
        if key not in seen:
            seen.add(key)
            sources.append({k: doc.metadata.get(k) for k in ("texte", "article", "alineas", "pages")})
    return sources


def answer(question, request_id: str, history: list | None = None) -> tuple[int, dict, dict]:
    """(code HTTP, corps JSON, en-têtes). `question` est le champ reçu, pas encore validé ; `history` : les
    échanges précédents de la session (mémoire du Runtime, P8.7)."""
    start = time.time()
    try:
        if not isinstance(question, str):
            raise BadRequest("Le champ « question » (texte) est obligatoire.")
        # ask() valide aussi la longueur (couche 4 de l'ADR-0026)
        result = ask(get_graph(), question, get_settings(), None, history)
    except BadRequest as exc:  # erreur du visiteur : message explicite
        log("bad_request", request_id=request_id, reason=str(exc))
        return 400, {"error": str(exc), "request_id": request_id}, {}
    except Exception as exc:
        unavailable = classify_upstream(exc)
        if unavailable:  # service amont limité, lent ou en pause : le visiteur peut réessayer
            logger.warning("upstream_unavailable", extra={"request_id": request_id, "reason": unavailable.reason,
                                                          "errorCode": unavailable.code})
            return (503, {"error": unavailable.message, "request_id": request_id},
                    {"retry-after": str(unavailable.retry_after)})
        # défaut interne : détail dans les journaux, jamais exposé au visiteur
        logger.exception("internal_error", extra={"request_id": request_id})
        return 500, {"error": "Erreur interne. Réessayez plus tard.", "request_id": request_id}, {}

    log("answered", request_id=request_id, latency_ms=round((time.time() - start) * 1000),
        question_chars=len(question),  # la longueur, pas le contenu (confidentialité des visiteurs)
        # Noms des outils SEULEMENT : search_constitution reçoit la question comme argument (confidentialité).
        tools=[call.split("(", 1)[0] for call in result.tool_calls], refused=result.refused,
        input_tokens=result.input_tokens, output_tokens=result.output_tokens)
    return 200, {"answer": result.answer, "sources": format_sources(result), "request_id": request_id}, {}


if __name__ == "__main__":
    configure_local_logging()
    status, body, _ = answer(" ".join(sys.argv[1:]) or "Que dit le 49.3 ?", "local")
    print(status, json.dumps(body, ensure_ascii=False, indent=2))
