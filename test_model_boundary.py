"""Check outgoing data while preserving exact local evidence and paths."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from agent_tools import redact_model_result
from knowledge_agent import build_model_payload
from mcp_client import invoke_mcp_agent
from test_demo_agent import FakeClient, call, response


def test_legacy_payload_redacts_question_and_rejects_sensitive_filenames():
    payload = build_model_payload("Contact 13800138000", [])
    assert "13800138000" not in payload["question"]
    with pytest.raises(ValueError, match="filename"):
        build_model_payload("Contact", [{
            "path": "13800138000.md", "chunk_id": 1,
            "start": 0, "end": 6, "content": "Contact",
        }])


def test_tool_payload_rejects_sensitive_filenames_without_leaking_value():
    with pytest.raises(ValueError, match="filename") as error:
        redact_model_result([{"path": "13800138000.md", "preview": "Contact"}])
    assert "13800138000" not in str(error.value)


def test_mcp_model_boundary_preserves_local_originals(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    original = "Contact details: 13800138000, 110101199001011234."
    (docs / "contact.md").write_text(original, encoding="utf-8")
    args = SimpleNamespace(
        docs=docs, search_mode="keyword", index_dir=tmp_path / "index",
        embedding_cache=tmp_path / "models", min_similarity=0.48,
    )
    client = FakeClient([
        response(call("search", '{"query":"Contact details"}', 1)),
        response(call("read", '{"path":"contact.md","chunk_id":1}', 2)),
        response(text="Contact details are redacted. [contact.md | chunk 1]"),
    ])
    result = asyncio.run(invoke_mcp_agent("Contact details 13800138000", args, client, "test"))
    assert result["read_sources"][("contact.md", 1)]["content"] == original
    history = client.history[-1]["input"]
    assert "13800138000" not in history[0]["content"]
    outputs = [json.loads(item["output"]) for item in history
               if isinstance(item, dict) and item.get("type") == "function_call_output"]
    assert outputs[0][0]["path"] == outputs[1]["path"] == "contact.md"
    assert "[PHONE REDACTED]" in outputs[0][0]["preview"]
    assert "[ID REDACTED]" in outputs[1]["content"]
    assert "13800138000" not in json.dumps(outputs)
    assert "110101199001011234" not in json.dumps(outputs)
