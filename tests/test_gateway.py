"""Outils découverts dans la Gateway (P8.5a) : une Gateway factice, aucun appel réseau."""

import json

import pytest

from rag_app.agent import ask, build_agent
from rag_app.errors import ToolUnavailable, classify_upstream
from rag_app.gateway import GatewayClient, McpError, gateway_tools, short_name

from conftest import FakeChatModel

SCHEMAS = [
    {"name": "constitution___get_article", "description": "Texte exact d'un article.",
     "inputSchema": {"type": "object", "properties": {"number": {"type": "string"}}, "required": ["number"]}},
    {"name": "constitution___search_constitution", "description": "Recherche par le sens.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
]
PASSAGE = {"text": "ARTICLE 49\nLe Premier ministre…", "texte": "Constitution de 1958", "article": "49",
           "alineas": "1-4", "page": 16, "pages": "16-17"}
DENIED = {"code": -32002, "message": "Tool Execution Denied: Tool call not allowed due to policy enforcement "
                                     "[No policy applies to the request (denied by default).]"}


class FakeGateway(GatewayClient):
    """Répond comme la vraie Gateway (formes constatées en P8.2 à P8.4) et enregistre les requêtes."""

    def __init__(self, call_reply=None):
        super().__init__("https://gw.example/mcp", credentials=None, region="eu-west-3")
        self.requests: list[tuple[dict, dict]] = []
        self.call_reply = call_reply or {"result": {"content": [{"type": "text", "text": json.dumps(
            {"passages": [PASSAGE]})}], "isError": False}}

    def _post(self, body: bytes, headers: dict) -> tuple[int, dict, str]:
        message = json.loads(body)
        self.requests.append((message, headers))
        reply = {"initialize": {"result": {"protocolVersion": "2025-03-26", "serverInfo": {"name": "gw"}}},
                 "tools/list": {"result": {"tools": SCHEMAS}},
                 "tools/call": self.call_reply}[message["method"]]
        return 200, {"Content-Type": "application/json", "Mcp-Session-Id": "session-1"}, json.dumps(
            {"jsonrpc": "2.0", "id": message["id"], **reply})


def tool(gateway: FakeGateway, name: str):
    return next(t for t in gateway_tools(gateway) if t.name == name)


def test_short_name_strips_the_target():
    assert short_name("constitution___get_article") == "get_article"
    assert short_name("get_article") == "get_article"


def test_tools_come_from_tools_list_with_their_description_and_schema():
    tools = gateway_tools(FakeGateway())
    assert [t.name for t in tools] == ["get_article", "search_constitution"]
    assert tools[0].description == "Texte exact d'un article."
    assert tools[0].args == {"number": {"type": "string"}}


def test_call_uses_the_full_name_and_turns_passages_into_documents():
    gateway = FakeGateway()
    content, docs = tool(gateway, "get_article").func(number="49")
    call = gateway.requests[-1][0]
    assert call["params"] == {"name": "constitution___get_article", "arguments": {"number": "49"}}
    assert "[page 16]" in content and docs[0].metadata["article"] == "49" and docs[0].page_content.startswith("ARTICLE 49")


def test_session_id_is_sent_back():
    gateway = FakeGateway()
    tool(gateway, "get_article").func(number="49")
    assert "Mcp-Session-Id" not in gateway.requests[0][1]  # initialize : pas encore de session
    assert gateway.requests[-1][1]["Mcp-Session-Id"] == "session-1"


def test_policy_denial_is_told_to_the_agent():
    """Le refus Cedar n'est pas une panne : l'agent le lit, et peut réessayer avec « 49 » au lieu de « 49-3 »."""
    content, docs = tool(FakeGateway({"error": DENIED}), "get_article").func(number="49-3")
    assert content.startswith("Appel refusé par la politique") and "corrige l'argument" in content and docs == []


def test_other_json_rpc_errors_raise():
    with pytest.raises(McpError):
        tool(FakeGateway({"error": {"code": -32603, "message": "boom"}}), "get_article").func(number="49")


FAILED = {"result": {"content": [{"type": "text", "text": "An internal error occurred."}], "isError": True}}


def test_tool_failure_is_an_upstream_outage_not_a_message_for_the_llm(settings):
    """Constaté : transmise au LLM, la panne devenait « ce n'est pas dans la Constitution ». Elle doit faire un 503."""
    graph = build_agent(FakeChatModel(), gateway_tools(FakeGateway(FAILED)), settings)
    with pytest.raises(Exception) as caught:
        ask(graph, "Qui vote les lois ?", settings)
    assert classify_upstream(caught.value).reason == "unavailable"
    assert any(isinstance(e, ToolUnavailable) for e in (caught.value, caught.value.__cause__, caught.value.__context__))


def test_tool_message_guides_the_agent():
    unknown = {"result": {"content": [{"type": "text", "text": json.dumps(
        {"passages": [], "message": "Aucun article numéro '99'. Utilise search_constitution."})}], "isError": False}}
    content, docs = tool(FakeGateway(unknown), "get_article").func(number="99")
    assert content.startswith("Aucun article") and docs == []


def test_agent_answers_with_gateway_tools_and_keeps_the_sources(settings):
    gateway = FakeGateway()
    result = ask(build_agent(FakeChatModel(), gateway_tools(gateway), settings), "Que dit l'article 49 ?", settings)
    assert result.tool_calls == ["get_article({'number': '49'})"]
    assert [d.metadata["pages"] for d in result.documents] == ["16-17"]


def test_agent_refuses_to_start_without_its_tools(settings):
    class OnlySearch(FakeGateway):
        def _post(self, body, headers):
            status, response_headers, text = super()._post(body, headers)
            reply = json.loads(text)
            if "tools" in reply.get("result", {}):
                reply["result"]["tools"] = SCHEMAS[1:]
            return status, response_headers, json.dumps(reply)

    with pytest.raises(ValueError, match="get_article"):
        build_agent(FakeChatModel(), gateway_tools(OnlySearch()), settings)
