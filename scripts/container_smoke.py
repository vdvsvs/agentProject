"""Check a running demo container without calling a remote model."""

import argparse
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    def request(path, payload=None, expected=200, headers=None):
        body = json.dumps(payload).encode() if payload is not None else None
        req = Request(args.url + path, data=body,
                      headers={"Content-Type": "application/json", **(headers or {})})
        try:
            response = urlopen(req, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            assert response.status == expected, (path, response.status)
            assert response.headers["Cache-Control"] == "no-store"
            raw = response.read()
            return json.loads(raw) if response.headers.get_content_type() == "application/json" else raw

    assert b"<!doctype html>" in request("/")
    assert request("/app.js")
    status = request("/api/status")
    documents = request("/api/documents")
    assert status["documents"] == len(documents) > 0
    first = documents[0]["path"]
    assert request("/api/document?" + urlencode({"path": first}))["content"]
    request("/api/document?path=../model_config.json", expected=404)
    query = {"question": "忘记密码怎么重置", "mode": "search", "allow_remote": False}
    result = request("/api/ask", query)
    assert result["sources"] and result["mode"] == "search"
    assert any(source["path"] == "accounts.md" for source in result["sources"])
    query["question"] = "月球基地氧气配额"
    assert request("/api/ask", query)["sources"] == []
    query.update(question="忘记密码", mode="answer")
    request("/api/ask", query, expected=403)
    query["allow_remote"] = True
    request("/api/ask", query, expected=403, headers={"Origin": "https://other.example"})
    print("Container HTTP smoke checks passed; no remote model called")


if __name__ == "__main__":
    main()
