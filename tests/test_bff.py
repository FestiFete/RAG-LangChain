"""Le BFF (P8.6b) : un Runtime factice, aucun appel réseau."""

import io
import json
from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from rag_bff import handler as bff

CONTEXT = SimpleNamespace(aws_request_id="bff-req-1")
SESSION = "page-" + "a" * 32


def event(body, method="POST", path="/api/ask", headers=None) -> dict:
    return {"rawPath": path, "body": body if isinstance(body, str) else json.dumps(body), "isBase64Encoded": False,
            "headers": headers or {}, "requestContext": {"http": {"method": method, "path": path}}}


class FakeRuntime:
    def __init__(self, envelope=None, error=None):
        self.envelope, self.error, self.calls = envelope, error, []

    def invoke_agent_runtime(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return {"statusCode": 200, "response": io.BytesIO(json.dumps(self.envelope).encode())}


@pytest.fixture
def runtime(monkeypatch):
    monkeypatch.setenv("RAG_RUNTIME_ARN", "arn:aws:bedrock-agentcore:eu-west-3:123456789012:runtime/rag_dev_agent-x")
    fake = FakeRuntime({"status": 200, "answer": "Réponse (page 33).", "sources": [{"article": "89"}],
                        "request_id": "rt-1"})
    monkeypatch.setattr(bff, "get_client", lambda: fake)
    return fake


def client_error(code: str, status: int) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": "…"}, "ResponseMetadata": {"HTTPStatusCode": status}},
                       "InvokeAgentRuntime")


def test_answer_keeps_the_public_contract(runtime):
    reply = bff.handler(event({"question": "Que dit l'article 89 ?"}), CONTEXT)
    body = json.loads(reply["body"])
    assert reply["statusCode"] == 200 and body["answer"].startswith("Réponse")
    assert body["request_id"] == "bff-req-1" and "status" not in body
    call = runtime.calls[0]
    assert call["qualifier"] == "live" and json.loads(call["payload"]) == {"question": "Que dit l'article 89 ?"}


def test_envelope_error_becomes_a_real_http_status_with_retry_after(runtime):
    runtime.envelope = {"status": 503, "error": "Le service est en pause.", "request_id": "rt-2", "retry_after": 3600}
    reply = bff.handler(event({"question": "Qui vote les lois ?"}), CONTEXT)
    assert reply["statusCode"] == 503 and reply["headers"]["retry-after"] == "3600"
    assert json.loads(reply["body"]) == {"error": "Le service est en pause.", "request_id": "bff-req-1"}


@pytest.mark.parametrize("body", ["pas du json", {"question": ""}, {"question": 3}, {"autre": "x"}, "x" * 5000])
def test_invalid_requests_never_wake_the_runtime(runtime, body):
    reply = bff.handler(event(body), CONTEXT)
    assert reply["statusCode"] == 400 and runtime.calls == []


def test_page_session_is_kept_and_a_bad_one_replaced(runtime):
    bff.handler(event({"question": "q"}, headers={"x-session-id": SESSION}), CONTEXT)
    bff.handler(event({"question": "q"}, headers={"x-session-id": "trop-court"}), CONTEXT)
    assert runtime.calls[0]["runtimeSessionId"] == SESSION
    assert runtime.calls[1]["runtimeSessionId"].startswith("bff-") and len(runtime.calls[1]["runtimeSessionId"]) >= 33


@pytest.mark.parametrize("code, status, expected, retry", [
    ("ThrottlingException", 429, 503, "60"),
    ("InternalServerException", 500, 503, "30"),
    ("RuntimeClientError", 424, 500, None),
    ("AccessDeniedException", 403, 503, "3600"),  # coupe-circuit budgétaire : en pause (ADR-0093)
])
def test_runtime_errors_are_classified(runtime, code, status, expected, retry):
    runtime.error = client_error(code, status)
    reply = bff.handler(event({"question": "q"}), CONTEXT)
    assert reply["statusCode"] == expected and reply["headers"].get("retry-after") == retry


def test_timeout_is_503(runtime):
    runtime.error = ReadTimeoutError(endpoint_url="https://bedrock-agentcore")
    reply = bff.handler(event({"question": "q"}), CONTEXT)
    assert reply["statusCode"] == 503 and reply["headers"]["retry-after"] == "10"


def test_health_and_routes(runtime):
    assert bff.handler(event(None, "GET", "/api/health"), CONTEXT)["statusCode"] == 200
    assert bff.handler(event(None, "GET", "/api/ask"), CONTEXT)["statusCode"] == 405
    assert bff.handler(event(None, "GET", "/ailleurs"), CONTEXT)["statusCode"] == 404
    assert runtime.calls == []


@pytest.mark.parametrize("envelope_status, logged", [(200, "answered"), (400, "bad_request"),
                                                    (503, "upstream_unavailable"), (500, "internal_error")])
def test_log_events_match_the_observability_filters(runtime, caplog, envelope_status, logged):
    """Les filtres de la couche observability comptent ces événements (P8.6c) : mêmes noms que l'ancienne Lambda."""
    runtime.envelope = {"status": envelope_status, "error": "…", "answer": "…", "sources": [], "request_id": "rt"}
    with caplog.at_level("INFO", logger="rag_bff"):
        bff.handler(event({"question": "q"}), CONTEXT)
    assert [r.getMessage() for r in caplog.records] == [logged]


def test_forget_needs_the_page_session_and_asks_the_runtime_to_forget(runtime):
    runtime.envelope = {"status": 200, "forgotten": 3, "request_id": "rt"}
    missing = bff.handler(event({}, path="/api/forget"), CONTEXT)
    assert missing["statusCode"] == 400 and runtime.calls == []
    reply = bff.handler(event({}, path="/api/forget", headers={"x-session-id": SESSION}), CONTEXT)
    assert reply["statusCode"] == 200 and json.loads(reply["body"])["forgotten"] == 3
    assert json.loads(runtime.calls[0]["payload"]) == {"action": "forget"}
    assert runtime.calls[0]["runtimeSessionId"] == SESSION
