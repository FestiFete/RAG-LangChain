"""P4.1 — Serveur local qui imite CloudFront et le BFF : sert web/ et répond à /api/* avec le cœur du service.

Il vérifie, comme la chaîne CloudFront (OAC) → Function URL du BFF, que l'en-tête x-amz-content-sha256 est bien
l'empreinte SHA-256 du corps d'un POST : une page qui oublierait de la calculer échouerait ici aussi.
Sans Runtime ni mémoire : /api/forget répond qu'il n'y avait rien à oublier.

Usage (configuration RAG_* habituelle, ex. Bedrock + S3 Vectors) :
    RAG_MODEL_PROVIDER=bedrock RAG_AWS_PROFILE=rag-dev RAG_LLM_MODEL=eu.anthropic.claude-haiku-4-5-20251001-v1:0 \\
    RAG_EMBEDDING_MODEL=eu.cohere.embed-v4:0 RAG_VECTOR_STORE=s3vectors RAG_S3_VECTOR_BUCKET=rag-dev-vectors \\
    uv run python serve_web.py          # puis http://127.0.0.1:8000
"""

import hashlib
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from rag_app import service

WEB_DIR = Path(__file__).parent / "web"


class EdgeHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if not self.path.startswith("/api/"):
            return self.send_error(405)
        body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.headers.get("x-amz-content-sha256") != hashlib.sha256(body).hexdigest():
            # Ce que renverrait la Function URL : la signature de CloudFront ne correspondrait pas au corps
            return self.reply(403, {"message": "Empreinte x-amz-content-sha256 absente ou fausse"})
        path = self.path.split("?")[0]
        if path == "/api/forget":
            return self.reply(200, {"forgotten": 0, "request_id": "local"})
        if path != "/api/ask":
            return self.reply(404, {"error": "Ressource introuvable.", "request_id": "local"})
        try:
            payload = json.loads(body or b"{}")
        except json.JSONDecodeError:
            return self.reply(400, {"error": "Le corps de la requête doit être du JSON.", "request_id": "local"})
        question = payload.get("question") if isinstance(payload, dict) else None
        status, answer, headers = service.answer(question, "local")
        self.reply(status, answer, headers)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/health":
            return self.reply(200, {"status": "ok"})
        if self.path.startswith("/api/"):
            return self.reply(405, {"error": "Méthode non autorisée.", "request_id": "local"})
        super().do_GET()

    def reply(self, status: int, payload: dict, headers: dict | None = None):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    service.configure_local_logging()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), partial(EdgeHandler, directory=str(WEB_DIR)))
    print("Page de démonstration : http://127.0.0.1:8000  (Ctrl+C pour arrêter)")
    server.serve_forever()
