"""Check retrieval diagnostics against real rankings and known metric values."""

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest

from demo_agent import KnowledgeTools
from eval_retrieval import main, ranking_metrics, summarize
from test_vector_search import FakeEncoder
from vector_search import VectorKnowledgeTools


def test_ranking_metrics_measure_partial_evidence_and_rank():
    found = [
        {"path": "wrong.md", "chunk_id": 1},
        {"path": "policy.md", "chunk_id": 2},
        {"path": "policy.md", "chunk_id": 1},
    ]
    expected = [["policy.md", 1], ["policy.md", 2]]
    partial = ranking_metrics(found, expected, 2)
    assert partial["recall_at_k"] == 0.5
    assert partial["mrr_at_k"] == 0.5
    assert partial["ndcg_at_k"] == pytest.approx((1 / math.log2(3)) / (1 + 1 / math.log2(3)))
    assert partial["passed"] is False
    complete = ranking_metrics(found, expected, 3)
    assert complete["recall_at_k"] == 1 and complete["passed"] is True
    assert complete["mrr_at_k"] == 0.5
    miss = ranking_metrics(found, [["policy.md", 9]], 3)
    assert miss["recall_at_k"] == miss["mrr_at_k"] == miss["ndcg_at_k"] == 0


def test_no_answer_cases_do_not_inflate_ranking_metrics():
    empty = ranking_metrics([], [], 5)
    false_match = ranking_metrics([{"path": "irrelevant.md", "chunk_id": 1}], [], 5)
    assert empty["passed"] is True and false_match["passed"] is False
    assert empty["recall_at_k"] is empty["mrr_at_k"] is empty["ndcg_at_k"] is None
    cases = [{"runs": [{"metrics": empty, "elapsed_ms": 3.0}]},
             {"runs": [{"metrics": false_match, "elapsed_ms": 7.0}]}]
    summary = summarize(cases)
    assert summary["no_answer_false_positive_rate"] == 0.5
    assert summary["recall_at_k"] is summary["full_evidence_rate"] is None
    assert summary["latency_ms"]["p50"] == 5.0
    assert summary["latency_ms"]["p95"] == pytest.approx(6.8)
    assert summary["passed_cases"] == 1 and summary["measured_queries"] == 2


def test_keyword_trace_matches_search_and_stays_request_local(tmp_path):
    (tmp_path / "policy.md").write_text(
        "Password reset uses fictional-secret-value and user@example.test.\n\n"
        "Leave approval needs a manager.", encoding="utf-8"
    )
    tools = KnowledgeTools(tmp_path)

    def traced(query):
        stages = []
        found = tools._search(query, limit=5, trace=stages)
        assert found == tools.search(query)
        assert [stage["stage"] for stage in stages] == ["keyword"]
        assert all(stage["elapsed_ms"] >= 0 for stage in stages)
        return stages

    with ThreadPoolExecutor(max_workers=2) as pool:
        password, leave = list(pool.map(traced, ["password reset", "leave approval"]))
    assert password[0]["candidates"][0]["chunk_id"] == 1
    assert leave[0]["candidates"][0]["chunk_id"] == 2
    encoded = json.dumps([password, leave])
    assert all(value not in encoded for value in (
        "fictional-secret-value", "user@example.test", "password reset", "preview", "content"
    ))
    empty = []
    assert tools._search("", trace=empty) == []
    assert empty[0]["candidates"] == []


def test_hybrid_trace_explains_actual_rrf_without_network(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    (root / "accounts.md").write_text("password reset recovery", encoding="utf-8")
    (root / "leave.md").write_text("leave approval", encoding="utf-8")
    with patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")):
        tools = VectorKnowledgeTools(root, tmp_path / "index", encoder=FakeEncoder(), mode="hybrid")
        try:
            stages = []
            found = tools._search("leave approval", limit=2, trace=stages)
            assert found == tools.search("leave approval", limit=2)
            assert [stage["stage"] for stage in stages] == ["embedding", "vector", "keyword", "rrf"]
            assert stages[1]["min_similarity"] == 0.48
            assert stages[1]["queried_windows"] == 2
            assert stages[1]["filtered_windows"] == 1
            assert stages[1]["candidates"][0]["path"] == "accounts.md"
            assert stages[2]["candidates"][0]["path"] == "leave.md"
            assert {item["path"] for item in found} == {"accounts.md", "leave.md"}
            assert all(item["score"] == round(1 / 61, 6) for item in found)
            assert stages[-1]["candidates"] == [
                {"rank": rank, **{key: item[key] for key in ("path", "chunk_id", "score")}}
                for rank, item in enumerate(found, 1)
            ]
            assert all(stage["elapsed_ms"] >= 0 for stage in stages)
            overlap = []
            matching = tools._search("password reset", trace=overlap)
            assert matching[0]["score"] == round(2 / 61, 6)
            tools.mode = "vector"
            rejected = []
            assert tools._search("火星", trace=rejected) == []
            assert rejected[-1]["candidates"] == [] and rejected[-1]["filtered_windows"] == 2
        finally:
            tools.client.close()


def test_keyword_report_runs_real_cases_and_preserves_existing_files(tmp_path):
    output = tmp_path / "report.json"
    args = ["eval_retrieval.py", "--output", str(output), "--repeats", "2", "--warmup", "0"]
    with patch.object(sys, "argv", args), patch(
        "socket.socket.connect", side_effect=AssertionError("Network is forbidden")
    ):
        assert main() == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    result = report["modes"]["keyword"]
    assert result["summary"]["passed_cases"] == result["summary"]["case_count"] == 24
    assert result["summary"]["measured_queries"] == 48
    assert result["summary"]["recall_at_k"] == 1
    assert result["summary"]["no_answer_false_positive_rate"] == 0
    assert "paraphrase" in result["by_category"]
    assert len(report["corpus_sha256"]) == len(report["cases_sha256"]) == 64
    assert len(report["implementation_sha256"]["vector_search.py"]) == 64
    assert report["remote"] is False and report["repeats"] == 2
    assert "question" not in result["cases"][0]
    previous = output.read_bytes()
    with patch.object(sys, "argv", args), pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2 and output.read_bytes() == previous


@pytest.mark.parametrize("arguments", [
    ["--top-k", "0"], ["--repeats", "0"], ["--warmup", "-1"], ["--case", "unknown"]
])
def test_invalid_cli_options_fail_before_loading_models(tmp_path, arguments):
    with patch.object(sys, "argv", ["eval_retrieval.py", "--output", str(tmp_path / "out.json"),
                                    "--search-mode", "vector", *arguments]), patch(
        "eval_retrieval.load_tools", side_effect=AssertionError("Must validate first")
    ), pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_incomplete_retrieval_report_returns_failure(tmp_path):
    output = tmp_path / "miss.json"
    with patch.object(sys, "argv", ["eval_retrieval.py", "--output", str(output), "--top-k", "1",
                                    "--repeats", "1", "--case", "allowance_comparison"]):
        assert main() == 1
    summary = json.loads(output.read_text(encoding="utf-8"))["modes"]["keyword"]["summary"]
    assert summary["passed_cases"] == 0 and summary["recall_at_k"] == 0.5
    assert summary["no_answer_false_positive_rate"] is None


@pytest.mark.parametrize("mode", ["hybrid", "vector"])
@pytest.mark.parametrize("document_count, expected_queries", [(2, 1), (21, 2)])
def test_window_queries_skip_redundant_small_index_lookup(tmp_path, mode, document_count,
                                                         expected_queries):
    root = tmp_path / "docs"
    root.mkdir()
    (root / "accounts.md").write_text("password reset " * 60, encoding="utf-8")
    for index in range(document_count - 1):
        (root / f"leave-{index}.md").write_text("leave approval", encoding="utf-8")
    with patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")):
        tools = VectorKnowledgeTools(root, tmp_path / "index", encoder=FakeEncoder(), mode=mode)
        try:
            stages = []
            with patch.object(type(tools.collection), "query", wraps=tools.collection.query) as query:
                found = tools._search("password reset", trace=stages)
            assert [(item["path"], item["chunk_id"]) for item in found] == [("accounts.md", 1)]
            assert query.call_count == expected_queries
            vector_stage = next(stage for stage in stages if stage["stage"] == "vector")
            assert vector_stage["window_queries"] == expected_queries
            assert len(tools.vector_chunks) > len(tools.chunks)
            if document_count == 2:
                assert query.call_args.kwargs["n_results"] == len(tools.vector_chunks)
        finally:
            tools.client.close()


def test_challenge_suite_uses_its_own_corpus_and_fingerprint(tmp_path):
    output = tmp_path / "challenge.json"
    with patch.object(sys, "argv", ["eval_retrieval.py", "--suite", "challenge", "--output",
                                    str(output), "--case", "challenge_full_backup_retention",
                                    "--repeats", "1", "--warmup", "0"]):
        assert main() == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["selected_cases"] == ["challenge_full_backup_retention"]
    assert report["modes"]["keyword"]["summary"]["passed_cases"] == 1
    assert report["modes"]["keyword"]["cases"][0]["expected_sources"] == [["backup.md", 1]]
    assert len(report["implementation_sha256"]["eval_answers.py"]) == 64
