"""Offline checks for tool permissions and model loop behavior."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from agent_tools import EvidenceTools
from demo_agent import KnowledgeTools, MAX_STEPS, SAMPLE_DIR, run_agent
from eval_demo import main as run_evaluation


def response(*calls, text=""):
    return SimpleNamespace(output=list(calls), output_text=text)


def call(name, args, number):
    return SimpleNamespace(
        type="function_call", name=name, arguments=args, call_id=str(number)
    )


class FakeClient:
    def __init__(self, responses):
        self.queue = list(responses)
        self.history = []
        self.responses = self

    def create(self, **kwargs):
        self.history.append(kwargs)
        return self.queue.pop(0)


def main():
    tools = KnowledgeTools(SAMPLE_DIR)
    matches = tools.search("忘记密码怎么重置")
    assert matches and matches[0]["path"] == "accounts.md"
    assert tools.read("accounts.md", 1)["content"]
    assert "error" in tools.read("../model_config.json", 1)
    assert "error" in tools.read("accounts.md", 999)
    assert tools.search("") == []

    client = FakeClient(
        [
            response(call("search", '{"query":"忘记密码"}', 1)),
            response(call("read", '{"path":"accounts.md","chunk_id":3}', 2)),
            response(text="使用公司邮箱重置。[accounts.md | chunk 3]"),
        ]
    )
    result = run_agent("怎么重置密码", tools, client, "test-model")
    assert "已读取来源：" in result and "accounts.md | chunk 3" in result
    assert all(request["store"] is False for request in client.history)
    assert any(
        item.get("type") == "function_call_output"
        for item in client.history[-1]["input"]
        if isinstance(item, dict)
    )
    no_read = FakeClient([response(text="编造的回答")])
    assert "依据不足" in run_agent("未知问题", tools, no_read, "test-model")
    invalid = FakeClient(
        [response(call("read", '{"path":"../secret","chunk_id":1}', 1)), response()]
    )
    assert "依据不足" in run_agent("越界", tools, invalid, "test-model")
    malformed = FakeClient([
        response(call("search", '[]', 1), call("read", 'null', 2)), response()
    ])
    assert "依据不足" in run_agent("错误参数", tools, malformed, "test-model")
    looping = FakeClient(
        [response(call("search", '{"query":"密码"}', i)) for i in range(MAX_STEPS + 1)]
    )
    assert "轮次上限" in run_agent("密码", tools, looping, "test-model")
    assert len(looping.history) == MAX_STEPS + 1
    last_step = FakeClient(
        [
            response(call("search", '{"query":"忘记密码"}', 1)),
            *[
                response(call("read", '{"path":"accounts.md","chunk_id":3}', i))
                for i in range(2, MAX_STEPS + 1)
            ],
        ]
        + [response(text="最终回答。[accounts.md | chunk 3]")]
    )
    assert "最终回答" in run_agent("密码", tools, last_step, "test-model")
    with TemporaryDirectory() as directory:
        Path(directory, "note.md").write_text("public content", encoding="utf-8")
        assert KnowledgeTools(Path(directory)).search("public content")
    print("All demo tests passed")


def test_demo_agent_checks():
    main()


def test_loop_rejects_read_before_search():
    tools = KnowledgeTools(SAMPLE_DIR)
    client = FakeClient([
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 1)),
        response(text="This must not be accepted"),
    ])

    result = run_agent("Read an excerpt without searching", tools, client, "test-model")

    assert "依据不足" in result
    assert "error" in json.loads(client.history[1]["input"][-1]["output"])


def test_loop_isolates_reused_tools():
    tools = EvidenceTools(KnowledgeTools(SAMPLE_DIR))
    first = FakeClient([
        response(call("search", '{"query":"忘记密码"}', 1)),
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 2)),
        response(text="First request [accounts.md | chunk 3]"),
    ])
    assert "accounts.md | chunk 3" in run_agent("First request", tools, first, "test-model")
    second = FakeClient([
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 1)),
        response(text="Unsearched in this request"),
    ])

    assert "依据不足" in run_agent("Second request", tools, second, "test-model")
    assert "error" in json.loads(second.history[1]["input"][-1]["output"])
    assert not tools.searchable and not tools.read_sources


def test_model_tool_results_redact_sensitive_document_text(tmp_path):
    (tmp_path / "private.md").write_text(
        "联系方式 13800138000，证件号 110101199001011234。", encoding="utf-8"
    )
    tools = KnowledgeTools(tmp_path)
    client = FakeClient([
        response(call("search", '{"query":"联系方式"}', 1)),
        response(call("read", '{"path":"private.md","chunk_id":1}', 2)),
        response(text="已读取资料。"),
    ])

    evidence = EvidenceTools(tools)
    run_agent("联系方式 13800138000", evidence, client, "test-model")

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
    assert "13800138000" in evidence.read_sources[("private.md", 1)]["content"]


def test_evaluation_fails_when_expected_sources_are_missing(tmp_path):
    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("eval_demo.py")), "--docs", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )

    assert result.returncode == 1, result.stderr
    assert "Top-3 source hits: 0/12" in result.stdout
    assert "Paraphrase source hits: 0/4" in result.stdout


def test_keyword_baseline_reports_paraphrase_gaps_without_failing():
    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("eval_demo.py"))],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert "Top-3 source hits: 12/12; no-answer false matches: 0/3" in result.stdout
    assert "Paraphrase source hits: 1/4" in result.stdout
    assert "BASELINE | paraphrase:" in result.stdout
    assert "FAIL | paraphrase:" not in result.stdout


def test_evaluation_success(monkeypatch):
    import eval_demo

    expected_sources = dict(eval_demo.CASES + eval_demo.SEMANTIC_CASES)

    class MatchingTools:
        def search(self, question, limit):
            path = expected_sources[question]
            return [{"path": path}] if path else []

    monkeypatch.setattr(sys, "argv", ["eval_demo.py"])
    monkeypatch.setattr(eval_demo, "load_tools", lambda args: MatchingTools())
    monkeypatch.setattr(eval_demo, "KnowledgeTools", lambda root, **kwargs: MatchingTools())

    assert run_evaluation() == 0


def test_vector_evaluation_requires_paraphrase_hits(monkeypatch):
    import eval_demo

    expected_sources = dict(eval_demo.CASES)

    class MissingParaphrases:
        def search(self, question, limit):
            path = expected_sources.get(question)
            return [{"path": path}] if path else []

    monkeypatch.setattr(sys, "argv", ["eval_demo.py", "--search-mode", "vector"])
    monkeypatch.setattr(eval_demo, "load_tools", lambda args: MissingParaphrases())
    monkeypatch.setattr(eval_demo, "KnowledgeTools", lambda root, **kwargs: MissingParaphrases())

    assert run_evaluation() == 1


if __name__ == "__main__":
    main()
