"""Point d'entrée AWS Lambda (Function URL, format d'événement 2.0), appelé via CloudFront (ADR-0024).

Routes :
    POST /api/ask      {"question": "..."}  →  200 {"answer", "sources", "request_id"}
    GET  /api/health                        →  200 {"status": "ok"}

Erreurs (ADR-0064) : 400 requête invalide, 503 + Retry-After service amont indisponible (Bedrock limité, lent,
en pause), 500 défaut interne (détail dans les journaux seulement).

Le gestionnaire est volontairement fin : valider la requête, appeler l'agent, formater la réponse.
Toute la logique est dans le paquet (agent, store, providers).

Test local (sans AWS) :
    uv run python -m rag_app.handler "Que dit le 49.3 ?"
"""

import base64
import json
import logging
import sys
import time

from rag_app.agent import Answer, ask, build_agent, local_tools
from rag_app.config import get_settings
from rag_app.errors import BadRequest, classify_upstream
from rag_app.providers import build_chat_model
from rag_app.store import build_store
from rag_app.tracing import build_tracer

MAX_BODY_BYTES = 4096  # un corps plus gros ne peut pas être une question légitime

logger = logging.getLogger("rag_app")
logger.setLevel(logging.INFO)
# Bibliothèques tierces : avertissements seulement. Au niveau INFO, langchain_aws journalise les métadonnées de
# chaque appel Bedrock : du bruit facturé à l'ingestion, et un risque si une bibliothèque journalisait du contenu.
for _name in ("langchain_aws", "botocore", "boto3", "urllib3", "httpx"):
    logging.getLogger(_name).setLevel(logging.WARNING)
_graph = None  # construit une seule fois par environnement d'exécution (réutilisé entre les invocations)
_tracer = False  # False = pas encore construit ; None = traçage désactivé


def get_graph():
    """Le graphe (modèle, base, outils) est coûteux à construire : on le garde entre deux invocations.
    Seul le premier appel d'un environnement d'exécution (le « démarrage à froid ») le construit."""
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


def get_tracer():
    """Le client LangFuse (et la lecture des clés dans SSM) : une fois par démarrage à froid."""
    global _tracer
    if _tracer is False:
        _tracer = build_tracer(get_settings())
    return _tracer


def log(event: str, **fields) -> None:
    """Journal structuré. Dans Lambda (format de journaux JSON), les champs passés par `extra` deviennent des
    clés de premier niveau de l'objet JSON : Logs Insights les découvre seul (ADR-0052)."""
    logger.info(event, extra=fields)


# Attributs propres à tout LogRecord : ce qui n'en fait pas partie vient de `extra`.
_RECORD_ATTRIBUTES = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    """Pour l'exécution LOCALE : le même objet JSON que Lambda (niveau, message, champs `extra`)."""

    def format(self, record: logging.LogRecord) -> str:
        fields = {k: v for k, v in vars(record).items() if k not in _RECORD_ATTRIBUTES}
        entry = {"level": record.levelname, "message": record.getMessage(), **fields}
        if record.exc_info:
            entry["errorType"] = record.exc_info[0].__name__
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_local_logging() -> None:
    """Hors de Lambda (tests manuels, serve_web.py) : journaux JSON sur la sortie d'erreur."""
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[stream], force=True)


def response(status: int, body: dict, headers: dict | None = None) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": "no-store", **(headers or {})},
        "body": json.dumps(body, ensure_ascii=False),
    }


def error(status: int, message: str, request_id: str, headers: dict | None = None) -> dict:
    return response(status, {"error": message, "request_id": request_id}, headers)


def format_sources(result: Answer) -> list[dict]:
    """Sources sans doublon, dans l'ordre où l'agent les a reçues."""
    sources, seen = [], set()
    for doc in result.documents:
        key = (doc.metadata.get("texte"), doc.metadata.get("article"), doc.metadata.get("alineas"))
        if key not in seen:
            seen.add(key)
            sources.append({k: doc.metadata.get(k) for k in ("texte", "article", "alineas", "pages")})
    return sources


def parse_question(event: dict) -> str:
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
    if not isinstance(question, str):
        raise BadRequest("Le champ « question » (texte) est obligatoire.")
    return question


def handler(event: dict, context) -> dict:
    request_id = getattr(context, "aws_request_id", "local")
    http = event.get("requestContext", {}).get("http", {})
    method, path = http.get("method", ""), event.get("rawPath", "")

    if path == "/api/health":
        return response(200, {"status": "ok"}) if method == "GET" else error(405, "Méthode non autorisée.", request_id)
    if path != "/api/ask":
        return error(404, "Ressource introuvable.", request_id)
    if method != "POST":
        return error(405, "Méthode non autorisée.", request_id)
    try:
        question = parse_question(event)
    except BadRequest as exc:
        log("bad_request", request_id=request_id, reason=str(exc))
        return error(400, str(exc), request_id)
    status, body, headers = answer(question, request_id)
    return response(status, body, headers)


def answer(question, request_id: str, history: list | None = None) -> tuple[int, dict, dict]:
    """Le cœur commun à la Lambda et au Runtime (P8.5b) : (code HTTP, corps JSON, en-têtes).

    `question` est le champ reçu, pas encore validé. 400 requête invalide, 503 + Retry-After service amont
    indisponible, 500 défaut interne (ADR-0064) : la même réponse, quelle que soit l'enveloppe.
    """
    start = time.time()
    tracer = get_tracer()
    try:
        if not isinstance(question, str):
            raise BadRequest("Le champ « question » (texte) est obligatoire.")
        config = tracer.config() if tracer else None
        # ask() valide aussi la longueur (couche 4) ; history : les échanges précédents de la session (Runtime, P8.7)
        result = ask(get_graph(), question, get_settings(), config, history)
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
    finally:
        if tracer:
            tracer.flush()

    log("answered", request_id=request_id, latency_ms=round((time.time() - start) * 1000),
        question_chars=len(question),  # la longueur, pas le contenu (confidentialité des visiteurs)
        # Noms des outils SEULEMENT : search_constitution reçoit la question comme argument (confidentialité).
        tools=[call.split("(", 1)[0] for call in result.tool_calls], refused=result.refused,
        input_tokens=result.input_tokens, output_tokens=result.output_tokens)
    return 200, {"answer": result.answer, "sources": format_sources(result), "request_id": request_id}, {}


def make_event(method: str, path: str, body: dict | None = None) -> dict:
    """Construit un événement de Function URL (format 2.0) : pour les tests et l'exécution locale."""
    return {
        "version": "2.0", "rawPath": path, "isBase64Encoded": False,
        "body": json.dumps(body) if body is not None else None,
        "requestContext": {"http": {"method": method, "path": path}},
    }


if __name__ == "__main__":
    configure_local_logging()
    question = " ".join(sys.argv[1:]) or "Que dit le 49.3 ?"
    result = handler(make_event("POST", "/api/ask", {"question": question}), None)
    print(result["statusCode"], json.dumps(json.loads(result["body"]), ensure_ascii=False, indent=2))
