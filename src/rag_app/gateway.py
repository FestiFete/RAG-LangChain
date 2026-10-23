"""Les outils de l'agent, découverts dans la Gateway AgentCore par MCP (P8.5a, ADR-0078).

MCP est du JSON-RPC 2.0 sur HTTP : « initialize », « tools/list » (quels outils ?), « tools/call » (appelle-en un).
Chaque requête est signée SigV4 (service « bedrock-agentcore ») avec l'identité courante : le rôle du Runtime en
production, le rôle testeur en local (RAG_GATEWAY_ROLE_ARN). La Gateway, puis la politique Cedar, décident.

L'agent ne connaît plus les outils : il reçoit ceux que tools/list annonce, avec leur description et leur schéma.
Leur résultat JSON (des passages) redevient des Documents : les sources de la réponse sont conservées.
"""

import json
import urllib.error
import urllib.request
from itertools import count

from langchain_core.documents import Document
from langchain_core.tools import BaseTool, StructuredTool

from rag_app.agent import format_docs
from rag_app.config import Settings
from rag_app.errors import ToolUnavailable

PROTOCOL_VERSION = "2025-06-18"
TOOL_NAME_DELIMITER = "___"  # la Gateway nomme les outils « <cible>___<outil> »


class McpError(RuntimeError):
    """Une erreur JSON-RPC renvoyée par la Gateway, avec le code HTTP qui la portait."""

    def __init__(self, method: str, error: dict, status: int):
        super().__init__(f"{method} : {error}")
        self.code, self.message, self.status = error.get("code"), error.get("message", ""), status

    @property
    def denied_by_policy(self) -> bool:
        """Refus de la politique Cedar (P8.4) : HTTP 200, JSON-RPC -32002 (constaté, ADR-0076)."""
        return self.status == 200 and "policy enforcement" in self.message


def parse(content_type: str, body: str) -> dict:
    """Réponse JSON, ou flux SSE (« data: {...} ») : MCP autorise les deux."""
    if content_type.startswith("text/event-stream"):
        return json.loads([line[5:].strip() for line in body.splitlines() if line.startswith("data:")][-1])
    return json.loads(body)


class GatewayClient:
    """Client MCP minimal et synchrone. `credentials` : identifiants botocore, ou None (requête non signée)."""

    def __init__(self, url: str, credentials, region: str, timeout_s: int = 30):
        self._url, self._credentials, self._region, self._timeout_s = url, credentials, region, timeout_s
        self._ids, self._session_id, self._initialized = count(1), None, False

    def _post(self, body: bytes, headers: dict) -> tuple[int, dict, str]:
        """Un aller-retour HTTP ; une erreur HTTP (401, 403 : IAM) lève urllib.error.HTTPError."""
        request = urllib.request.Request(self._url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=self._timeout_s) as response:
            return response.status, dict(response.headers), response.read().decode()

    def rpc(self, method: str, params: dict | None = None) -> dict:
        from botocore.auth import SigV4Auth
        from botocore.awsrequest import AWSRequest

        message = {"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params or {}}
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        request = AWSRequest(method="POST", url=self._url, data=json.dumps(message), headers=headers)
        if self._credentials:
            SigV4Auth(self._credentials, "bedrock-agentcore", self._region).add_auth(request)  # corps et en-têtes
        status, response_headers, body = self._post(request.body, dict(request.headers))
        response_headers = {k.lower(): v for k, v in response_headers.items()}
        self._session_id = response_headers.get("mcp-session-id", self._session_id)
        reply = parse(response_headers.get("content-type", ""), body)
        if "error" in reply:
            raise McpError(method, reply["error"], status)
        return reply["result"]

    def initialize(self) -> dict:
        server = self.rpc("initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                         "clientInfo": {"name": "rag_app", "version": "1"}})
        self._initialized = True
        return server

    def list_tools(self) -> list[dict]:
        if not self._initialized:
            self.initialize()
        return self.rpc("tools/list")["tools"]

    def call_tool(self, name: str, arguments: dict) -> dict:
        if not self._initialized:
            self.initialize()
        return self.rpc("tools/call", {"name": name, "arguments": arguments})


def short_name(name: str) -> str:
    """« constitution___get_article » → « get_article » : le nom que voient le LLM et le graphe."""
    return name.split(TOOL_NAME_DELIMITER, 1)[-1]


def to_documents(payload: dict) -> list[Document]:
    """Les passages renvoyés par la Lambda d'outils (rag_tools.tools.passage) → des Documents, comme en local."""
    return [Document(page_content=p.get("text", ""), metadata={k: v for k, v in p.items() if k != "text"})
            for p in payload.get("passages", [])]


def make_tool(client: GatewayClient, spec: dict) -> BaseTool:
    """Un outil LangChain à partir de sa description MCP : nom, description et schéma viennent de la Gateway."""
    full_name = spec["name"]

    def call(**arguments) -> tuple[str, list[Document]]:
        try:
            result = client.call_tool(full_name, arguments)
        except McpError as exc:
            if exc.denied_by_policy:  # un REFUS : l'agent peut corriger son appel, il doit donc le lire
                return (f"Appel refusé par la politique de la Gateway ({exc.message}). Relis la description de "
                        f"l'outil et corrige l'argument, ou utilise un autre outil."), []
            raise
        text = "".join(block.get("text", "") for block in result.get("content", []))
        if result.get("isError"):  # une PANNE : l'agent n'y peut rien, elle remonte jusqu'au 503 (ADR-0064)
            raise ToolUnavailable(f"{full_name} : {text or 'échec'}")
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return text, []
        if "error" in payload or "message" in payload:  # arguments refusés, ou rien trouvé : le message guide l'agent
            return payload.get("error") or payload.get("message"), to_documents(payload)
        docs = to_documents(payload)
        return format_docs(docs), docs

    return StructuredTool(name=short_name(full_name), description=spec.get("description", ""),
                          args_schema=spec.get("inputSchema", {"type": "object", "properties": {}}),
                          func=call, response_format="content_and_artifact")


def build_gateway_client(settings: Settings) -> GatewayClient:
    """L'identité de l'agent : celle du processus (rôle du Runtime), ou le rôle RAG_GATEWAY_ROLE_ARN endossé."""
    import boto3

    if not settings.gateway_url:
        raise ValueError("RAG_GATEWAY_URL est obligatoire avec RAG_TOOLS_SOURCE=gateway.")
    session = boto3.Session(region_name=settings.aws_region, profile_name=settings.aws_profile)
    if settings.gateway_role_arn:  # en local : l'administrateur est refusé par la Gateway (ADR-0075)
        creds = session.client("sts").assume_role(RoleArn=settings.gateway_role_arn,
                                                  RoleSessionName="rag-app-local")["Credentials"]
        session = boto3.Session(aws_access_key_id=creds["AccessKeyId"], aws_secret_access_key=creds["SecretAccessKey"],
                                aws_session_token=creds["SessionToken"], region_name=settings.aws_region)
    return GatewayClient(settings.gateway_url, session.get_credentials(), settings.aws_region,
                         timeout_s=settings.aws_read_timeout_s * settings.aws_max_attempts)


def gateway_tools(client: GatewayClient) -> list[BaseTool]:
    """Les outils annoncés par la Gateway, filtrés par Cedar : un outil jamais autorisé n'apparaît pas."""
    return [make_tool(client, spec) for spec in client.list_tools()]
