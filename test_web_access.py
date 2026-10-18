"""Authenticate real HTTP requests and keep users' searches and reads separate."""

import base64
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import pytest

from demo_agent import KnowledgeTools
from test_web_server import FakeClient, call, response
from web_access import WebAccess, password_hash
from web_server import _create_handler


def authorization(user, password="fictional-password-123"):
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


def setup_access(tmp_path):
    root = tmp_path / "docs"
    for name, filename, text in (("alpha", "handbook.md", "password reset ALPHA"),
                                 ("beta", "private.md", "password reset BETA")):
        (root / name).mkdir(parents=True)
        (root / name / filename).write_text(text, encoding="utf-8")
    config = {"users": {name: {"password_hash": password_hash("fictional-password-123"),
                                "docs": name, "allow_remote": name == "alpha"}
                        for name in ("alpha", "beta")}}
    config_file = tmp_path / "users.json"
    config_file.write_text(json.dumps(config), encoding="utf-8")
    audit = tmp_path / "audit.jsonl"
    return root, config_file, audit


def test_authentication_document_scopes_remote_policy_and_audit(tmp_path, monkeypatch):
    root, config, audit = setup_access(tmp_path)
    access = WebAccess(root, config, KnowledgeTools, audit)
    monkeypatch.setenv("KNOWLEDGE_AGENT_API_KEY", "fictional-model-key")
    client = FakeClient()
    client.queue = [
        response(call("search", {"query": "password reset"}, 1)),
        response(call("read", {"path": "../beta/private.md", "chunk_id": 1}, 2),
                 call("read", {"path": "handbook.md", "chunk_id": 1}, 3)),
        response(text="ALPHA [handbook.md | chunk 1]"),
    ]
    server = ThreadingHTTPServer(("127.0.0.1", 0), _create_handler(
        root, None, lambda config, key: client, "langgraph", access,
    ))
    worker = threading.Thread(target=server.serve_forever)
    worker.start()

    def request(method, path, user=None, body=None, extra=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        headers = {"Content-Type": "application/json", **(extra or {})}
        if user:
            headers["Authorization"] = authorization(user)
        try:
            connection.request(method, path, json.dumps(body) if body else None, headers)
            result = connection.getresponse()
            return result.status, result.read(), result.getheader("WWW-Authenticate")
        finally:
            connection.close()

    query = {"question": "password reset", "mode": "search", "allow_remote": False}
    try:
        for method, path in (("GET", "/"), ("HEAD", "/app.js"),
                             ("GET", "/api/documents"), ("POST", "/api/ask")):
            status, _, challenge = request(method, path, body=query if method == "POST" else None)
            assert status == 401 and challenge.startswith("Basic ")
        assert request("GET", "/api/status", extra={"Authorization": authorization("alpha", "wrong")})[0] == 401
        assert request("GET", "/api/status", extra={"Authorization": "Basic invalid!"})[0] == 401
        assert request("GET", "/api/status", extra={"Authorization": authorization("unknown")})[0] == 401
        for user, expected, forbidden in (("alpha", "handbook.md", "BETA"), ("beta", "private.md", "ALPHA")):
            status, body, _ = request("GET", "/api/documents", user)
            assert status == 200 and json.loads(body) == [{"path": expected, "chunks": 1}]
            status, body, _ = request("POST", "/api/ask", user, query)
            assert status == 200 and forbidden not in body.decode()
            assert json.loads(body)["sources"][0]["path"] == expected
            assert request("GET", "/api/document?path=../beta/private.md", user)[0] == 404
        query.update(mode="answer", allow_remote=True)
        assert request("POST", "/api/ask", "beta", query)[0] == 403
        status, body, _ = request("POST", "/api/ask", "alpha", query)
        assert status == 200 and "BETA" not in body.decode()
        assert [source["path"] for source in json.loads(body)["sources"]] == ["handbook.md"]
        assert request("HEAD", "/api/documents", "alpha")[0] == 405
        assert request("POST", "/api/ask", "alpha", extra={"Content-Length": "0"})[0] == 400
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
    records = [json.loads(line) for line in audit.read_text().splitlines()]
    assert {row["status"] for row in records} >= {200, 400, 401, 403, 404, 405}
    assert all(set(row) == {"time", "user", "action", "status", "elapsed_ms"} for row in records)
    raw = audit.read_text()
    for secret in ("ALPHA", "BETA", "handbook.md", "password reset", "fictional-password", "fictional-model-key"):
        assert secret not in raw


def test_scope_cannot_escape_root_and_audit_must_be_external(tmp_path):
    root, config_file, audit = setup_access(tmp_path)
    config = json.loads(config_file.read_text())
    config["users"]["alpha"]["docs"] = ".."
    config_file.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="authorized root"):
        WebAccess(root, config_file, KnowledgeTools, audit)
    config["users"]["alpha"]["docs"] = "alpha"
    config_file.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="outside"):
        WebAccess(root, config_file, KnowledgeTools, root / "audit.jsonl")


def test_explicit_https_origin_with_proxy_does_not_trust_forwarded_headers(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_PUBLIC_ORIGIN", "https://knowledge.example.test")
    server = ThreadingHTTPServer(("127.0.0.1", 0), _create_handler(
        tmp_path, KnowledgeTools(tmp_path), None, "loop",
    ))
    worker = threading.Thread(target=server.serve_forever)
    worker.start()
    try:
        for origin, expected in (("https://knowledge.example.test", 200), ("https://evil.example.test", 403)):
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            connection.request("POST", "/api/ask", json.dumps({
                "question": "password reset", "mode": "search", "allow_remote": False,
            }), {"Content-Type": "application/json", "Origin": origin,
                 "X-Forwarded-Host": "evil.example.test", "X-Forwarded-Proto": "https"})
            result = connection.getresponse()
            assert result.status == expected
            result.read()
            connection.close()
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("GET", "/api/documents", headers={"Host": "rebind.example.test"})
        result = connection.getresponse()
        assert result.status == 421
        result.read()
        connection.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def test_model_key_file_and_conflicting_sources(tmp_path, monkeypatch):
    from knowledge_agent import get_model_api_key

    secret = tmp_path / "model-key"
    secret.write_text("fictional-file-key\n", encoding="utf-8")
    monkeypatch.delenv("KNOWLEDGE_AGENT_API_KEY", raising=False)
    monkeypatch.setenv("KNOWLEDGE_AGENT_API_KEY_FILE", str(secret))
    assert get_model_api_key("unused") == "fictional-file-key"
    monkeypatch.setenv("KNOWLEDGE_AGENT_API_KEY", "fictional-env-key")
    with pytest.raises(ValueError, match="exactly one"):
        get_model_api_key("unused")
    monkeypatch.delenv("KNOWLEDGE_AGENT_API_KEY")
    secret.write_text("")
    with pytest.raises(RuntimeError, match="empty"):
        get_model_api_key("unused")
    monkeypatch.setenv("KNOWLEDGE_AGENT_API_KEY_FILE", str(tmp_path / "missing"))
    with pytest.raises(RuntimeError, match="unreadable"):
        get_model_api_key("unused")
