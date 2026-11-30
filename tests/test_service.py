"""Le cœur du service (rag_app.service, ADR-0089) : réponse, sources, erreurs classées, journaux sans contenu."""

import json
import logging

import pytest

from rag_app import service as s
from rag_app.agent import REFUSAL, build_agent, local_tools

from conftest import FakeChatModel, FakeStore, make_doc


@pytest.fixture(autouse=True)
def fake_graph(monkeypatch, settings):
    """Remplace le vrai graphe (modèle, base) par un graphe construit sur des doublures."""
    store = FakeStore({"49": [make_doc("49", 16, "1-4"), make_doc("49", 17, "1-4")]})  # doublon volontaire
    graph = build_agent(FakeChatModel(), local_tools(store, settings), settings)
    monkeypatch.setattr(s, "get_graph", lambda: graph)
    monkeypatch.setattr(s, "get_settings", lambda: settings)


def ask(question):
    status, body, _ = s.answer(question, "req-123")
    return status, body


def test_answer_with_deduplicated_sources():
    status, body = ask("Que dit le 49.3 ?")
    assert status == 200
    assert body["answer"] == "Réponse de test (page 16)."
    assert body["request_id"] == "req-123"
    assert body["sources"] == [{"texte": "Constitution de 1958", "article": "49", "alineas": "1-4", "pages": "16"}]


@pytest.mark.parametrize("question, message", [
    (None, "question"),
    (42, "question"),
    ("   ", "vide"),
    ("x" * 600, "caractères"),
])
def test_bad_questions_return_400_with_explicit_message(question, message):
    status, body = ask(question)
    assert status == 400 and message in body["error"]


def test_internal_error_is_not_leaked(monkeypatch):
    def broken():
        raise RuntimeError("secret interne : arn:aws:bedrock:...")
    monkeypatch.setattr(s, "get_graph", broken)
    status, body = ask("Qui vote la loi ?")
    assert status == 500
    assert "secret" not in body["error"] and "arn" not in body["error"]


def test_refusal_returns_no_sources(monkeypatch, settings):
    store = FakeStore({"67": [make_doc("67", 20, "1-3")]})
    graph = build_agent(FakeChatModel(reply=REFUSAL + " Je ne parle que de la Constitution."), local_tools(store, settings), settings)
    monkeypatch.setattr(s, "get_graph", lambda: graph)
    status, body = ask("Une recette de tarte tatin ?")
    assert status == 200 and body["answer"] == REFUSAL and body["sources"] == []


@pytest.mark.parametrize("question, tool", [
    ("Que dit le 49.3 ? (texte confidentiel du visiteur)", "get_article"),
    ("Qui vote la loi, texte confidentiel du visiteur ?", "search_constitution"),  # la question devient l'argument
])
def test_structured_log_without_question_content(caplog, question, tool):
    """Journaux : des champs structurés (extra), mais JAMAIS le texte de la question (confidentialité)."""
    with caplog.at_level("INFO", logger="rag_app"):
        ask(question)
    record = next(r for r in caplog.records if r.getMessage() == "answered")
    assert record.request_id == "req-123" and record.question_chars == len(question)
    assert record.refused is False and record.tools == [tool]
    assert all("confidentiel" not in s.JsonFormatter().format(r) for r in caplog.records)


def test_json_formatter_outputs_extra_fields():
    record = logging.makeLogRecord({"msg": "answered", "levelname": "INFO", "latency_ms": 12})
    assert json.loads(s.JsonFormatter().format(record)) == {"level": "INFO", "message": "answered", "latency_ms": 12}


def test_third_party_loggers_are_quiet():
    assert all(logging.getLogger(n).getEffectiveLevel() >= logging.WARNING for n in ("langchain_aws", "botocore"))


def test_throttled_upstream_returns_503_with_retry_after(monkeypatch, caplog):
    from botocore.exceptions import ClientError

    def throttled():
        raise ClientError({"Error": {"Code": "ThrottlingException", "Message": "Rate exceeded"}}, "Converse")
    monkeypatch.setattr(s, "get_graph", throttled)
    with caplog.at_level("INFO", logger="rag_app"):
        status, _, headers = s.answer("Qui vote la loi ?", "req-123")
    assert status == 503 and headers["retry-after"] == "60"
    messages = [r.getMessage() for r in caplog.records]
    assert "upstream_unavailable" in messages and "internal_error" not in messages


def test_configuration_error_is_500_not_400(monkeypatch):
    """Avant l'ADR-0064, une ValueError de configuration sortait en 400 avec son message interne."""
    def misconfigured():
        raise ValueError("RAG_S3_VECTOR_BUCKET est obligatoire avec RAG_VECTOR_STORE=s3vectors.")
    monkeypatch.setattr(s, "get_graph", misconfigured)
    status, body = ask("Qui vote la loi ?")
    assert status == 500 and "RAG_" not in body["error"]
