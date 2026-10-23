"""Contrat HTTP du Runtime (P8.5b) : /ping et /invocations, avec un agent factice (aucun appel réseau)."""

import pytest
from starlette.testclient import TestClient

pytest.importorskip("bedrock_agentcore")  # groupe « runtime » : absent de l'image de la Lambda

from rag_app import handler  # noqa: E402
from rag_app.agent import build_agent, local_tools  # noqa: E402
from rag_app.runtime import app  # noqa: E402

from conftest import FakeChatModel, FakeStore, make_doc  # noqa: E402

HEADERS = {"X-Amzn-Bedrock-AgentCore-Runtime-Request-Id": "req-1", "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": "s" * 33}


@pytest.fixture
def client(settings, monkeypatch):
    graph = build_agent(FakeChatModel(), local_tools(FakeStore({"49": [make_doc("49", 16, "1-4")]}), settings), settings)
    monkeypatch.setattr(handler, "get_graph", lambda: graph)
    monkeypatch.setattr(handler, "get_tracer", lambda: None)
    monkeypatch.setattr(handler, "get_settings", lambda: settings)
    return TestClient(app)


def test_ping(client):
    assert client.get("/ping").json()["status"] == "Healthy"


def test_invocation_answers_with_sources_and_the_runtime_request_id(client):
    reply = client.post("/invocations", json={"question": "Que dit l'article 49 ?"}, headers=HEADERS)
    assert reply.status_code == 200 and reply.json()["status"] == 200
    assert reply.json()["request_id"] == "req-1" and reply.json()["sources"][0]["article"] == "49"


@pytest.mark.parametrize("payload", [{}, {"question": 3}, {"question": "  "}, ["question"]])
def test_invalid_payloads_are_400_in_the_envelope(client, payload):
    """Toujours HTTP 200 : un 4xx du conteneur deviendrait un 424 au Runtime, sans corps (ADR-0080)."""
    reply = client.post("/invocations", json=payload, headers=HEADERS)
    assert reply.status_code == 200 and reply.json()["status"] == 400 and "error" in reply.json()


def test_outage_is_503_with_retry_after_in_the_envelope(client, monkeypatch):
    from rag_app.errors import ToolUnavailable

    def broken():
        raise ToolUnavailable("constitution___search_constitution : An internal error occurred.")

    monkeypatch.setattr(handler, "get_graph", broken)
    reply = client.post("/invocations", json={"question": "Qui vote les lois ?"}, headers=HEADERS)
    assert reply.status_code == 200
    assert reply.json()["status"] == 503 and reply.json()["retry_after"] == 30 and "error" in reply.json()


# --- Mémoire de la conversation (P8.7) -------------------------------------------------------------------------
from rag_app import runtime as runtime_module  # noqa: E402

from test_memory import FakeMemoryClient, memory  # noqa: E402

SESSION_HEADERS = {**HEADERS, "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": "s" * 40}


def test_answer_is_remembered_then_replayed_in_the_same_session(client, monkeypatch):
    m = memory()
    monkeypatch.setattr(runtime_module, "get_memory", lambda: m)
    first = client.post("/invocations", json={"question": "Que dit l'article 49 ?"}, headers=SESSION_HEADERS).json()
    second = client.post("/invocations", json={"question": "Et ensuite ?"}, headers=SESSION_HEADERS).json()
    assert first["status"] == second["status"] == 200
    assert first["remembered_turns"] == 0 and second["remembered_turns"] == 1


def test_forget_action_erases_the_session(client, monkeypatch):
    m = memory()
    monkeypatch.setattr(runtime_module, "get_memory", lambda: m)
    client.post("/invocations", json={"question": "Que dit l'article 49 ?"}, headers=SESSION_HEADERS)
    reply = client.post("/invocations", json={"action": "forget"}, headers=SESSION_HEADERS).json()
    assert reply == {"status": 200, "forgotten": 1, "request_id": "req-1"}


def test_memory_outage_never_prevents_the_answer(client, monkeypatch):
    broken = FakeMemoryClient()
    broken.fail = True
    monkeypatch.setattr(runtime_module, "get_memory", lambda: memory(broken))
    reply = client.post("/invocations", json={"question": "Que dit l'article 49 ?"}, headers=SESSION_HEADERS).json()
    assert reply["status"] == 200 and reply["remembered_turns"] == 0


def test_tracing_variables_lists_names_only(monkeypatch):
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "otlp")
    monkeypatch.setenv("AWS_REDACT_SPAN_ATTRIBUTES", "gen_ai.input.messages")
    monkeypatch.setenv("RAG_MEMORY_ID", "secret-ish")
    names = runtime_module.tracing_variables()
    assert "OTEL_TRACES_EXPORTER" in names and "AWS_REDACT_SPAN_ATTRIBUTES" in names
    assert "RAG_MEMORY_ID" not in names and "otlp" not in names
