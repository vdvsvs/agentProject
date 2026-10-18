"""Exercise web endpoints over a real local HTTP connection."""

import json
import os
import threading
from io import BytesIO
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.parse import quote
from unittest.mock import Mock, patch

import pytest

from demo_agent import KnowledgeTools
from test_vector_search import FakeEncoder
from vector_search import VectorKnowledgeTools
from web_server import _create_handler


def response(*calls, text=""):
    return SimpleNamespace(output=list(calls), output_text=text)


def call(name, args, number):
    return SimpleNamespace(
        type="function_call", name=name, arguments=json.dumps(args), call_id=str(number)
    )


class FakeClient:
    def __init__(self):
        self.responses = self
        self.queue = [
            response(call("search", {"query": "password reset"}, 1)),
            response(
                call("read", {"path": "../outside.md", "chunk_id": 1}, 2),
                call("read", {"path": "handbook.md", "chunk_id": 1}, 3),
            ),
            response(text="Use the reset form. [handbook.md | chunk 1]"),
        ]

    def create(self, **kwargs):
        return self.queue.pop(0)


def main(mode="keyword", workflow="langgraph"):
    with TemporaryDirectory() as directory:
        root = Path(directory) / "docs"
        root.mkdir()
        (root / "handbook.md").write_text(
            "Use the password reset form.", encoding="utf-8"
        )
        clients = [FakeClient()]
        tools = KnowledgeTools(root) if mode == "keyword" else VectorKnowledgeTools(
            root, Path(directory) / "index", mode=mode, encoder=FakeEncoder(),
        )

        def make_client(config, key):
            return clients.pop(0)

        with patch.dict(os.environ, {"KNOWLEDGE_AGENT_API_KEY": "test-key"}):
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _create_handler(root, tools, make_client, workflow),
            )
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)

            def request(method, path, body=None, headers=None):
                connection.request(
                    method,
                    path,
                    body=json.dumps(body) if body is not None else None,
                    headers={"Content-Type": "application/json", **(headers or {})},
                )
                result = connection.getresponse()
                return result.status, json.loads(result.read())

            try:
                connection.request("GET", "/app.js")
                script = connection.getresponse()
                content = script.read()
                assert script.status == 200 and content
                assert script.getheader("Cache-Control") == "no-store"
                status, data = request("GET", "/api/status")
                assert status == 200 and data["documents"] == 1
                assert data["chunks"] == 1 and data["model_ready"]
                status, data = request("GET", "/api/documents")
                assert status == 200 and data == [{"path": "handbook.md", "chunks": 1}]
                status, data = request(
                    "GET", f"/api/document?path={quote('handbook.md')}"
                )
                assert status == 200 and data["content"] == "Use the password reset form."
                assert request("GET", "/api/document?path=../outside.md")[0] == 404
                query = {
                    "question": "password reset",
                    "mode": "search",
                    "allow_remote": False,
                }
                status, data = request("POST", "/api/ask", query)
                assert status == 200 and data["sources"][0]["path"] == "handbook.md"
                assert data["mode"] == "search"
                query["mode"] = "answer"
                assert request("POST", "/api/ask", query)[0] == 403
                query["allow_remote"] = True
                assert request(
                    "POST", "/api/ask", query, {"Origin": "https://other.example"}
                )[0] == 403
                assert request(
                    "POST", "/api/ask", query, {"Content-Type": "text/plain"}
                )[0] == 415
                if mode == "keyword" and workflow == "langgraph":
                    for _ in range(100):
                        assert request("GET", "/api/status")[0] == 200
                        assert request(
                            "POST", "/api/ask", query, {"Origin": "https://other.example"}
                        )[0] == 403
                status, data = request("POST", "/api/ask", query)
                assert status == 200 and data["sources"][0]["path"] == "handbook.md"
                assert len(data["sources"]) == 1 and data["mode"] == "answer"
                assert "Use the reset form." in data["answer"]
                unauthorized = FakeClient()
                unauthorized.queue = [
                    response(call("read", {"path": "handbook.md", "chunk_id": 1}, 1)),
                    response(text="Unverified answer"),
                ]
                clients.append(unauthorized)
                status, data = request("POST", "/api/ask", query)
                assert status == 200 and data["sources"] == []
                assert "依据不足" in data["answer"]
                assert request("POST", "/api/ask", {"question": ""})[0] == 400
                print(f"Web API integration tests passed: {mode}")
            finally:
                connection.close()
                server.shutdown()
                server.server_close()
                worker.join()
                if mode != "keyword":
                    tools.client.close()


def test_web_api_modes():
    for mode in ("keyword", "vector", "hybrid"):
        main(mode)


def test_web_loop_workflow():
    main(workflow="loop")


@pytest.mark.parametrize("path,headers,expected", [
    ("/api/ask", {"Origin": "https://other.example"}, 403),
    ("/api/ask", {"Content-Type": "text/plain"}, 415),
    ("/api/missing", {}, 404),
])
def test_rejected_post_consumes_bounded_body_before_reply(tmp_path, path, headers, expected):
    handler_class = _create_handler(tmp_path, KnowledgeTools(tmp_path), None, "loop")
    handler = handler_class.__new__(handler_class)
    body = b'{"question":"test","mode":"answer","allow_remote":true}'
    handler.path = path
    handler.headers = {
        "Host": "127.0.0.1", "Content-Length": str(len(body)),
        "Content-Type": "application/json", **headers,
    }
    handler.rfile = BytesIO(body)

    def fail(status, message):
        assert status == expected
        assert handler.rfile.tell() == len(body), "Unread POST bytes at connection close"

    handler.fail = fail
    handler.do_POST()


@pytest.mark.parametrize("length,stream,expected", [
    ("65537", BytesIO(b"unread"), 400),
    ("invalid", BytesIO(b"unread"), 400),
    ("0", BytesIO(b""), 400),
    ("5", BytesIO(b"{}"), 400),
    ("5", Mock(read=Mock(side_effect=TimeoutError)), 408),
])
def test_post_body_limits(tmp_path, length, stream, expected):
    handler_class = _create_handler(tmp_path, KnowledgeTools(tmp_path), None, "loop")
    handler = handler_class.__new__(handler_class)
    handler.headers = {"Content-Length": length}
    handler.rfile = stream
    handler.fail = Mock()
    handler.do_POST()
    assert handler.fail.call_args.args[0] == expected
    if length in {"65537", "invalid", "0"}:
        assert stream.tell() == 0


if __name__ == "__main__":
    for mode in ("keyword", "vector", "hybrid"):
        main(mode)
