"""Local read-only knowledge base web server."""

import argparse
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.parse import parse_qs, urlsplit

from keyring.errors import KeyringError

from agent_tools import EvidenceTools
from demo_agent import KnowledgeTools, SAMPLE_DIR, run_agent
from knowledge_agent import (
    build_grounded_response,
    get_model_api_key,
    load_model_config,
    RemoteDataError,
)
from web_access import WebAccess, Workspace, allowed_host

WEB_DIR = Path(__file__).with_name("web")


def model_credentials():
    config = load_model_config()
    key = get_model_api_key(config["credential_name"])
    return config, key


def _create_handler(root, tools, client_factory, workflow, access=None):
    workspace = Workspace(root, tools) if access is None else None
    public_origin = os.environ.get("KNOWLEDGE_PUBLIC_ORIGIN", "")
    if public_origin:
        parsed = urlsplit(public_origin)
        if parsed.scheme != "https" or not parsed.netloc or parsed.path or parsed.query or parsed.fragment:
            raise ValueError("KNOWLEDGE_PUBLIC_ORIGIN must be an HTTPS origin without a path")

    class Handler(SimpleHTTPRequestHandler):
        timeout = 10

        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(WEB_DIR), **kwargs)

        def log_message(self, format, *args):
            # URLs and questions may contain private document names or user input.
            pass

        def handle_one_request(self):
            self.started = perf_counter()
            self.user, self.action = None, "request"
            super().handle_one_request()

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            super().end_headers()

        def send_response(self, code, message=None):
            if access is not None:
                access.audit(getattr(self, "user", None), getattr(self, "action", "request"),
                             code, perf_counter() - self.started)
            super().send_response(code, message)

        def authorize(self):
            self.started = perf_counter()
            self.user = None
            path = urlsplit(self.path).path
            self.action = {"/api/status": "status", "/api/documents": "list",
                           "/api/document": "read", "/api/ask": "ask"}.get(path, "page")
            if not allowed_host(self.headers.get("Host", ""), public_origin):
                self.fail(421, "Use localhost or the configured public origin")
                return False
            if access is None:
                self.workspace = workspace
                return True
            identity = access.authenticate(self.headers.get("Authorization"))
            if identity:
                self.user, self.workspace = identity
                return True
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Knowledge Workspace", charset="UTF-8"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False

        def send_json(self, value, status=200):
            payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def fail(self, status, message):
            self.send_json({"error": message}, status)

        def do_GET(self):
            if not self.authorize():
                return
            scope = self.workspace
            documents, tools, counts = scope.documents, scope.tools, scope.counts
            url = urlsplit(self.path)
            if url.path == "/api/status":
                try:
                    model_credentials()
                    ready = scope.allow_remote
                except (RuntimeError, ValueError, OSError, ImportError, KeyringError):
                    ready = False
                self.send_json({
                    "name": scope.root.name,
                    "documents": len(documents),
                    "chunks": len(tools.chunks),
                    "model_ready": ready,
                })
            elif url.path == "/api/documents":
                self.send_json([
                    {"path": path, "chunks": counts[path]}
                    for path in documents
                ])
            elif url.path == "/api/document":
                paths = parse_qs(url.query).get("path", [])
                if len(paths) != 1 or paths[0] not in documents:
                    self.fail(404, "Document not found")
                else:
                    self.send_json({"path": paths[0], "content": documents[paths[0]]})
            elif url.path.startswith("/api/"):
                self.fail(404, "Endpoint not found")
            else:
                super().do_GET()

        def do_HEAD(self):
            if not self.authorize():
                return
            if urlsplit(self.path).path.startswith("/api/"):
                self.send_response(405)
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                super().do_HEAD()

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", ""))
                if not 0 < size <= 65536:
                    raise ValueError
            except ValueError:
                self.fail(400, "Invalid request length")
                return
            try:
                # Consume bounded input before rejecting; unread bytes can reset the socket.
                body = self.rfile.read(size)
            except TimeoutError:
                self.fail(408, "Request body timed out")
                return
            if len(body) != size:
                self.fail(400, "Incomplete request body")
                return
            if not self.authorize():
                return
            tools = self.workspace.tools
            if urlsplit(self.path).path != "/api/ask":
                self.fail(404, "Endpoint not found")
                return
            origin = self.headers.get("Origin")
            expected_origin = public_origin or f"http://{self.headers.get('Host')}"
            if origin and origin != expected_origin:
                self.fail(403, "Cross-origin requests are not allowed")
                return
            if self.headers.get("Content-Type", "").split(";", 1)[0].strip() != "application/json":
                self.fail(415, "Expected application/json")
                return
            try:
                request = json.loads(body)
            except (ValueError, UnicodeDecodeError):
                self.fail(400, "Invalid JSON request")
                return
            if (
                not isinstance(request, dict)
                or not isinstance(request.get("question"), str)
                or not request["question"].strip()
                or request.get("mode") not in ("search", "answer")
                or type(request.get("allow_remote")) is not bool
            ):
                self.fail(400, "Expected question, mode, and allow_remote")
                return
            question = request["question"].strip()
            if len(question) > 4000:
                self.fail(400, "Question is too long")
                return
            if request["mode"] == "search":
                sources = [
                    tools.read(str(item["path"]), int(item["chunk_id"]))
                    for item in tools.search(question)
                ]
                self.send_json({
                    "answer": build_grounded_response(question, sources),
                    "sources": sources,
                    "mode": "search",
                })
                return
            if not request["allow_remote"]:
                self.fail(403, "Remote model use requires explicit permission")
                return
            if not self.workspace.allow_remote:
                self.fail(403, "Remote model use is disabled for this user")
                return
            try:
                config, key = model_credentials()
            except (RuntimeError, ValueError, OSError, ImportError, KeyringError):
                self.fail(503, "Model credential or configuration unavailable")
                return
            client = None
            try:
                if client_factory is None:
                    from openai import OpenAI

                    client = OpenAI(
                        api_key=key,
                        base_url=config["base_url"],
                        timeout=30,
                        max_retries=0,
                    )
                else:
                    client = client_factory(config, key)
                evidence = EvidenceTools(tools)
                if workflow == "langgraph":
                    from graph_agent import run_graph_agent

                    answer = run_graph_agent(question, evidence, client, config["model"])
                else:
                    answer = run_agent(question, evidence, client, config["model"])
            except RemoteDataError:
                self.fail(422, "Sensitive data blocked from remote transmission; use local search")
                return
            except Exception:
                # Provider errors can contain credentials or private document text.
                self.fail(502, "Model request failed")
                return
            finally:
                if client_factory is None and client is not None:
                    client.close()
            self.send_json({
                "answer": f"模型生成，请核对下方来源：\n{answer}",
                "sources": list(evidence.read_sources.values()),
                "mode": "answer",
            })

    return Handler


def create_handler(root: Path, client_factory=None):
    return _create_handler(root, KnowledgeTools(root), client_factory, "langgraph")


def main():
    from vector_search import add_retrieval_arguments, load_tools

    parser = argparse.ArgumentParser(description="Local knowledge base web interface")
    parser.add_argument("--docs", type=Path, default=SAMPLE_DIR)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--workflow", choices=("loop", "langgraph"), default="langgraph")
    add_retrieval_arguments(parser)
    args = parser.parse_args()
    args.docs = args.docs.resolve()
    users_file = os.environ.get("KNOWLEDGE_USERS_FILE")
    access = None
    if users_file:
        from copy import copy

        def scoped_tools(directory):
            scoped = copy(args)
            scoped.docs = directory
            return load_tools(scoped)

        audit_file = os.environ.get("KNOWLEDGE_AUDIT_FILE")
        if not audit_file:
            parser.error("KNOWLEDGE_USERS_FILE requires KNOWLEDGE_AUDIT_FILE")
        access = WebAccess(args.docs, users_file, scoped_tools, audit_file)
    handler = _create_handler(args.docs, None if access else load_tools(args), None, args.workflow, access)
    with ThreadingHTTPServer((args.host, args.port), handler) as server:
        print(f"Listening on http://{args.host}:{server.server_port}")
        server.serve_forever()


if __name__ == "__main__":
    main()
