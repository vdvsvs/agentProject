"""Offline graph branches, per-request evidence and bounded execution."""

import asyncio
import json
import os
from unittest.mock import patch

from demo_agent import KnowledgeTools, MAX_STEPS, SAMPLE_DIR
from graph_agent import build_agent_graph, invoke_agent_graph, run_graph_agent
from test_demo_agent import FakeClient, call, response


def main():
    tools = KnowledgeTools(SAMPLE_DIR)
    nodes = build_agent_graph(tools, FakeClient([]), "test-model").get_graph().nodes
    assert {"model", "tools", "finish", "limit"} <= nodes.keys()
    client = FakeClient([
        response(call("search", '{"query":"忘记密码"}', 1)),
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 2)),
        response(text="通过公司邮箱恢复。[accounts.md | chunk 3]"),
    ])
    with asyncio.Runner() as runner:
        with patch.dict(os.environ, {"LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": "test-key"}), patch(
            "socket.socket.connect", side_effect=AssertionError("External tracing is forbidden"),
        ):
            result = runner.run(invoke_agent_graph("密码如何恢复", tools, client, "test-model"))
    assert result["steps"] == 2 and len(result["read_sources"]) == 1
    assert "accounts.md | chunk 3" in result["answer"]
    assert "通过公司邮箱恢复" in result["answer"]
    assert all(request["store"] is False for request in client.history)
    for args in ('[]', 'null', '{"query":"密码","extra":true}'):
        invalid = FakeClient([response(call("search", args, 1)), response()])
        assert "依据不足" in run_graph_agent("密码", tools, invalid, "test-model")
    unsearched = FakeClient([
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 1)), response(),
    ])
    assert "依据不足" in run_graph_agent("密码", tools, unsearched, "test-model")
    assert "error" in json.loads(unsearched.history[-1]["input"][-1]["output"])
    outside = FakeClient([
        response(call("search", '{"query":"忘记密码"}', 1)),
        response(call("read", '{"path":"../private.md","chunk_id":1}', 2)), response(),
    ])
    assert "依据不足" in run_graph_agent("密码", tools, outside, "test-model")
    looping = FakeClient([
        response(call("search", '{"query":"密码"}', i)) for i in range(MAX_STEPS + 1)
    ])
    assert "轮次上限" in run_graph_agent("密码", tools, looping, "test-model")
    assert len(looping.history) == MAX_STEPS + 1
    last = FakeClient([
        response(call("search", '{"query":"忘记密码"}', 1)),
        *[response(call("read", '{"path":"accounts.md","chunk_id":3}', i)) for i in range(MAX_STEPS - 1)],
        response(text="最后一轮成功。[accounts.md | chunk 3]"),
    ])
    assert "最后一轮成功" in run_graph_agent("密码", tools, last, "test-model")
    try:
        run_graph_agent(" ", tools, FakeClient([]), "test-model")
    except ValueError:
        pass
    else:
        raise AssertionError("Empty question must fail before a model request")
    print("LangGraph branch, evidence and step-limit tests passed")


def test_graph_workflow_checks():
    main()


def test_graph_model_tool_results_redact_sensitive_document_text(tmp_path):
    (tmp_path / "private.md").write_text(
        "联系方式 13800138000，证件号 110101199001011234。", encoding="utf-8"
    )
    tools = KnowledgeTools(tmp_path)
    client = FakeClient([
        response(call("search", '{"query":"联系方式"}', 1)),
        response(call("read", '{"path":"private.md","chunk_id":1}', 2)),
        response(text="已读取资料。"),
    ])

    result = asyncio.run(invoke_agent_graph("联系方式 13800138000", tools, client, "test-model"))

    model_outputs = [
        item["output"]
        for request in client.history
        for item in request["input"]
        if isinstance(item, dict) and item.get("type") == "function_call_output"
    ]
    assert model_outputs and all("13800138000" not in output for output in model_outputs)
    assert all("110101199001011234" not in output for output in model_outputs)
    assert any("[PHONE REDACTED]" in output and "[ID REDACTED]" in output for output in model_outputs)
    assert "13800138000" not in client.history[0]["input"][0]["content"]
    assert "13800138000" in result["read_sources"][("private.md", 1)]["content"]


if __name__ == "__main__":
    main()
