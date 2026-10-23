import base64
import json

import pytest

from rag_app import handler as h
from rag_app.agent import REFUSAL, build_agent, local_tools

from conftest import FakeChatModel, FakeStore, make_doc


class Context:
    aws_request_id = "req-123"


@pytest.fixture(autouse=True)
def fake_graph(monkeypatch, settings):
    """Remplace le vrai graphe (modèle, base) par un graphe construit sur des doublures."""
    store = FakeStore({"49": [make_doc("49", 16, "1-4"), make_doc("49", 17, "1-4")]})  # doublon volontaire
    graph = build_agent(FakeChatModel(), local_tools(store, settings), settings)
    monkeypatch.setattr(h, "get_graph", lambda: graph)
    monkeypatch.setattr(h, "get_settings", lambda: settings)
    monkeypatch.setattr(h, "_tracer", None)  # traçage désactivé (testé à part, test_tracing.py)


def call(event):
    result = h.handler(event, Context())
    return result["statusCode"], json.loads(result["body"])


def test_ask_returns_answer_and_deduplicated_sources():
    status, body = call(h.make_event("POST", "/api/ask", {"question": "Que dit le 49.3 ?"}))
    assert status == 200
    assert body["answer"] == "Réponse de test (page 16)."
    assert body["request_id"] == "req-123"
    assert body["sources"] == [{"texte": "Constitution de 1958", "article": "49", "alineas": "1-4", "pages": "16"}]


def test_base64_encoded_body_is_decoded():
    event = h.make_event("POST", "/api/ask")
    event["body"] = base64.b64encode(json.dumps({"question": "Que dit le 49.3 ?"}).encode()).decode()
    event["isBase64Encoded"] = True
    assert call(event)[0] == 200


@pytest.mark.parametrize("body, message", [
    ("pas du json", "JSON"),
    (json.dumps({"autre": "champ"}), "question"),
    (json.dumps({"question": 42}), "question"),
    (json.dumps({"question": "   "}), "vide"),
    (json.dumps({"question": "x" * 600}), "caractères"),
    ("x" * 5000, "volumineuse"),
])
def test_bad_requests_return_400_with_explicit_message(body, message):
    event = h.make_event("POST", "/api/ask")
    event["body"] = body
    status, payload = call(event)
    assert status == 400 and message in payload["error"]


def test_health_route():
    assert call(h.make_event("GET", "/api/health")) == (200, {"status": "ok"})


def test_unknown_path_and_wrong_method():
    assert call(h.make_event("GET", "/api/autre"))[0] == 404
    assert call(h.make_event("GET", "/api/ask"))[0] == 405


def test_internal_error_is_not_leaked(monkeypatch):
    def broken():
        raise RuntimeError("secret interne : arn:aws:bedrock:...")
    monkeypatch.setattr(h, "get_graph", broken)
    status, body = call(h.make_event("POST", "/api/ask", {"question": "Qui vote la loi ?"}))
    assert status == 500
    assert "secret" not in body["error"] and "arn" not in body["error"]


def test_refusal_returns_no_sources(monkeypatch, settings):
    store = FakeStore({"67": [make_doc("67", 20, "1-3")]})
    graph = build_agent(FakeChatModel(reply=REFUSAL + " Je ne parle que de la Constitution."), local_tools(store, settings), settings)
    monkeypatch.setattr(h, "get_graph", lambda: graph)
    status, body = call(h.make_event("POST", "/api/ask", {"question": "Une recette de tarte tatin ?"}))
    assert status == 200 and body["answer"] == REFUSAL and body["sources"] == []


@pytest.mark.parametrize("question, tool", [
    ("Que dit le 49.3 ? (texte confidentiel du visiteur)", "get_article"),
    ("Qui vote la loi, texte confidentiel du visiteur ?", "search_constitution"),  # la question devient l'argument
])
def test_structured_log_without_question_content(caplog, question, tool):
    """Journaux : des champs structurés (extra), mais JAMAIS le texte de la question (confidentialité)."""
    with caplog.at_level("INFO", logger="rag_app"):
        call(h.make_event("POST", "/api/ask", {"question": question}))
    record = next(r for r in caplog.records if r.getMessage() == "answered")
    assert record.request_id == "req-123" and record.question_chars == len(question)
    assert record.refused is False and record.tools == [tool]
    assert all("confidentiel" not in h.JsonFormatter().format(r) for r in caplog.records)


def test_json_formatter_outputs_extra_fields():
    record = h.logging.makeLogRecord({"msg": "answered", "levelname": "INFO", "latency_ms": 12})
    assert h.json.loads(h.JsonFormatter().format(record)) == {"level": "INFO", "message": "answered", "latency_ms": 12}


def test_third_party_loggers_are_quiet():
    assert all(h.logging.getLogger(n).getEffectiveLevel() >= h.logging.WARNING for n in ("langchain_aws", "botocore"))


def test_throttled_upstream_returns_503_with_retry_after(monkeypatch, caplog):
    from botocore.exceptions import ClientError

    def throttled():
        raise ClientError({"Error": {"Code": "ThrottlingException", "Message": "Rate exceeded"}}, "Converse")
    monkeypatch.setattr(h, "get_graph", throttled)
    with caplog.at_level("INFO", logger="rag_app"):
        result = h.handler(h.make_event("POST", "/api/ask", {"question": "Qui vote la loi ?"}), Context())
    assert result["statusCode"] == 503 and result["headers"]["retry-after"] == "60"
    messages = [r.getMessage() for r in caplog.records]
    assert "upstream_unavailable" in messages and "internal_error" not in messages


def test_configuration_error_is_500_not_400(monkeypatch):
    """Avant l'ADR-0064, une ValueError de configuration sortait en 400 avec son message interne."""
    def misconfigured():
        raise ValueError("RAG_S3_VECTOR_BUCKET est obligatoire avec RAG_VECTOR_STORE=s3vectors.")
    monkeypatch.setattr(h, "get_graph", misconfigured)
    status, body = call(h.make_event("POST", "/api/ask", {"question": "Qui vote la loi ?"}))
    assert status == 500 and "RAG_" not in body["error"]


def test_tracing_flush_failure_does_not_break_the_answer(monkeypatch, caplog):
    from rag_app.tracing import Tracer

    class BrokenClient:
        def flush(self):
            raise TimeoutError("LangFuse injoignable")
    tracer = Tracer(BrokenClient(), "pk", "dev")
    monkeypatch.setattr(h, "_tracer", tracer)
    monkeypatch.setattr(tracer, "config", lambda: None)
    with caplog.at_level("WARNING", logger="rag_app"):
        status, _ = call(h.make_event("POST", "/api/ask", {"question": "Que dit le 49.3 ?"}))
    assert status == 200 and any(r.getMessage() == "tracing_flush_failed" for r in caplog.records)
