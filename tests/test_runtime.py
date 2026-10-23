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
