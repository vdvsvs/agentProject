"""Unit tests for the independent BM25 retrieval baseline."""

import argparse
import json
from collections import Counter
from pathlib import Path

import bm25_search
from bm25_search import BM25KnowledgeTools, tokenize
from eval_answers import _load_cases, EVALUATION_DIR
from eval_retrieval import evaluate_case, validate_span_cases
from vector_search import add_retrieval_arguments, load_tools


def _span_benchmark():
    root = Path(__file__).resolve().parent
    docs = root / "evaluation" / "docs"
    cases = json.loads(
        (root / "evaluation" / "retrieval_cases.json").read_text(encoding="utf-8")
    )
    validate_span_cases(cases, docs)
    return docs, cases


def test_bm25_ranks_relevant_excerpt_and_returns_source_identity(tmp_path: Path):
    (tmp_path / "travel.md").write_text(
        "国内出差酒店住宿上限为480元。\n\n会议室预约需要提前一天。",
        encoding="utf-8",
    )
    (tmp_path / "accounts.md").write_text(
        "忘记密码后通过企业邮箱重置。",
        encoding="utf-8",
    )
    tools = BM25KnowledgeTools(tmp_path)
    results = tools.search("酒店住宿报销上限是多少？", limit=3)

    assert results
    assert results[0]["path"] == "travel.md"
    assert {"path", "chunk_id", "score", "preview"} <= results[0].keys()
    excerpt = tools.read(results[0]["path"], results[0]["chunk_id"])
    assert excerpt["content"]


def test_bm25_preserves_relevant_results_on_span_benchmark():
    docs, cases = _span_benchmark()
    tools = BM25KnowledgeTools(docs)
    answerable = [case for case in cases if case["relevant_spans"]]

    for case in answerable:
        results = tools.search(case["question"], limit=5)
        metrics = evaluate_case(case, results, tools.by_id, top_k=5)
        assert metrics["recall_at_5"] == 1.0, case["id"]


def test_bm25_abstains_on_all_three_no_answer_span_benchmark_queries():
    docs, cases = _span_benchmark()
    tools = BM25KnowledgeTools(docs)
    no_answer = [case for case in cases if not case["relevant_spans"]]

    assert {case["id"] for case in no_answer} == {
        "no_equity", "no_catering", "no_wifi"
    }
    for case in no_answer:
        assert tools.search(case["question"], limit=5) == [], case["id"]


def test_strict_floor_does_not_trade_the_three_span_abstentions_for_long_tail_recall(
    monkeypatch,
):
    """The measured long-tail score is below the floor but above a no-answer score."""
    cases = _load_cases(EVALUATION_DIR)
    tail = next(case for case in cases if case["id"] == "long_document_tail")
    docs = EVALUATION_DIR / "docs"
    tools = BM25KnowledgeTools(docs)

    assert tools.search(tail["question"], limit=5) == []
    assert tools.search("餐饮补贴每月上限是多少？", limit=5) == []

    monkeypatch.setattr(bm25_search, "MIN_BM25_SCORE", 0.0)
    raw_tail = tools.search(tail["question"], limit=1)[0]["score"]
    raw_no_answer = tools.search("餐饮补贴每月上限是多少？", limit=1)[0]["score"]
    assert raw_tail < 8.0
    assert raw_no_answer > raw_tail


def test_strict_floor_challenge_recall_loss_is_concentrated_in_fixed_paraphrase_cases():
    cases = _load_cases(EVALUATION_DIR / "challenge")
    tools = BM25KnowledgeTools(EVALUATION_DIR / "challenge" / "docs")
    missed = set()
    for case in cases:
        expected = set(map(tuple, case["expected_sources"]))
        if not expected:
            continue
        found = {
            (result["path"], result["chunk_id"])
            for result in tools.search(case["question"], limit=5)
        }
        if not expected.issubset(found):
            missed.add(case["id"])

    assert missed == {
        "challenge_production_approval",
        "challenge_offline_training",
        "challenge_online_training",
        "challenge_visitor_booking",
        "challenge_visitor_return",
        "challenge_p2_timing",
        "challenge_small_purchase",
        "challenge_purchase_acceptance",
        "challenge_training_comparison",
    }


def test_bm25_returns_no_results_for_empty_or_unmatched_queries(tmp_path: Path):
    (tmp_path / "note.md").write_text("会议室预约提前一天。", encoding="utf-8")
    tools = BM25KnowledgeTools(tmp_path)

    assert tools.search("") == []
    assert tools.search("火星基地氧气配额") == []
    assert tools.search("会议室", limit=0) == []


def test_bm25_validates_parameters(tmp_path: Path):
    (tmp_path / "note.md").write_text("测试内容。", encoding="utf-8")
    try:
        BM25KnowledgeTools(tmp_path, k1=0)
    except ValueError as error:
        assert "k1" in str(error)
    else:
        raise AssertionError("BM25 must reject non-positive k1")



def test_bm25_tokenizer_preserves_repeated_term_frequency():
    frequencies = Counter(tokenize("哈哈哈哈"))
    assert frequencies["哈哈"] == 3


def test_bm25_supports_per_query_diagnostic_trace(tmp_path: Path):
    (tmp_path / "note.md").write_text("酒店住宿上限为480元。", encoding="utf-8")
    tools = BM25KnowledgeTools(tmp_path)
    trace = []

    results = tools._search("酒店住宿上限", trace=trace)

    assert results == tools.search("酒店住宿上限")
    assert trace[0]["stage"] == "bm25"
    assert (trace[0]["k1"], trace[0]["b"]) == (1.5, 0.75)



def test_bm25_mode_is_exposed_through_common_retrieval_loader(tmp_path: Path):
    (tmp_path / "note.md").write_text("酒店住宿报销上限为480元。", encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs", type=Path, default=tmp_path)
    add_retrieval_arguments(parser)
    args = parser.parse_args(["--search-mode", "bm25"])
    tools = load_tools(args)

    assert isinstance(tools, BM25KnowledgeTools)
    assert tools.search("酒店住宿上限")
