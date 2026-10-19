"""P4.1 — Serveur local qui imite CloudFront : sert web/ et transmet /api/* au gestionnaire Lambda.

Il vérifie, comme la chaîne CloudFront (OAC) → Function URL, que l'en-tête x-amz-content-sha256 est bien
l'empreinte SHA-256 du corps d'un POST : une page qui oublierait de la calculer échouerait ici aussi.

Usage (configuration RAG_* habituelle, ex. Bedrock + S3 Vectors) :
    RAG_MODEL_PROVIDER=bedrock RAG_AWS_PROFILE=rag-dev RAG_LLM_MODEL=eu.anthropic.claude-haiku-4-5-20251001-v1:0 \\
    RAG_EMBEDDING_MODEL=eu.cohere.embed-v4:0 RAG_VECTOR_STORE=s3vectors RAG_S3_VECTOR_BUCKET=rag-dev-vectors \\
    uv run python serve_web.py          # puis http://127.0.0.1:8000
"""

import hashlib
import json
import logging
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from rag_app import handler as lambda_handler

WEB_DIR = Path(__file__).parent / "web"


class Context:
    aws_request_id = "local"


class EdgeHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if not self.path.startswith("/api/"):
            return self.send_error(405)
        body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.headers.get("x-amz-content-sha256") != hashlib.sha256(body).hexdigest():
            # Ce que renverrait la Function URL : la signature de CloudFront ne correspondrait pas au corps
            return self.reply(403, {"message": "Empreinte x-amz-content-sha256 absente ou fausse"})
        self.forward("POST", body.decode("utf-8"))

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self.forward("GET", None)
        super().do_GET()

    def forward(self, method: str, body: str | None):
        event = lambda_handler.make_event(method, self.path.split("?")[0])
        event["body"] = body
        result = lambda_handler.handler(event, Context())
        self.reply(result["statusCode"], json.loads(result["body"]))

    def reply(self, status: int, payload: dict):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    logging.basicConfig(stream=sys.stderr, format="%(message)s")
    server = ThreadingHTTPServer(("127.0.0.1", 8000), partial(EdgeHandler, directory=str(WEB_DIR)))
    print("Page de démonstration : http://127.0.0.1:8000  (Ctrl+C pour arrêter)")
    server.serve_forever()
