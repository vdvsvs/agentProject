"""Unit tests for the independent BM25 retrieval baseline."""

import argparse
from collections import Counter
from pathlib import Path

from bm25_search import BM25KnowledgeTools, tokenize
from vector_search import add_retrieval_arguments, load_tools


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
    for parameters, expected in (
        ({"k1": float("nan")}, "k1"),
        ({"b": float("inf")}, "b"),
        ({"min_score": float("nan")}, "min_score"),
    ):
        try:
            BM25KnowledgeTools(tmp_path, **parameters)
        except ValueError as error:
            assert expected in str(error)
        else:
            raise AssertionError(f"BM25 must reject non-finite {expected}")


def test_bm25_score_threshold_can_abstain_without_changing_default(tmp_path: Path):
    (tmp_path / "rules.md").write_text("访客车辆须提前一天登记。", encoding="utf-8")

    default_tools = BM25KnowledgeTools(tmp_path)
    assert default_tools.search("访客车辆登记")

    strict_tools = BM25KnowledgeTools(tmp_path, min_score=100)
    assert strict_tools.search("访客车辆登记") == []


def test_bm25_synonym_expansion_is_configurable_for_ablation(tmp_path: Path):
    (tmp_path / "rules.md").write_text("酒店住宿报销标准为480元。", encoding="utf-8")

    expanded = BM25KnowledgeTools(tmp_path, expand_synonyms=True)
    disabled = BM25KnowledgeTools(tmp_path, expand_synonyms=False)
    assert expanded.search("旅馆上限")
    assert disabled.search("旅馆上限") == []


def test_bm25_parameters_are_exposed_through_evaluation_loader(tmp_path: Path):
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs", type=Path, default=tmp_path)
    add_retrieval_arguments(parser)
    args = parser.parse_args([
        "--search-mode", "bm25", "--bm25-k1", "1.2",
        "--bm25-b", "0.5", "--bm25-min-score", "0.25",
        "--bm25-no-synonyms",
    ])
    tools = load_tools(args)
    assert isinstance(tools, BM25KnowledgeTools)
    assert tools.k1 == 1.2
    assert tools.b == 0.5
    assert tools.min_score == 0.25
    assert tools.expand_synonyms is False



def test_bm25_tokenizer_preserves_repeated_term_frequency():
    frequencies = Counter(tokenize("哈哈哈哈"))
    assert frequencies["哈哈"] == 3



def test_bm25_mode_is_exposed_through_common_retrieval_loader(tmp_path: Path):
    (tmp_path / "note.md").write_text("酒店住宿报销上限为480元。", encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs", type=Path, default=tmp_path)
    add_retrieval_arguments(parser)
    args = parser.parse_args(["--search-mode", "bm25"])
    tools = load_tools(args)

    assert isinstance(tools, BM25KnowledgeTools)
    assert tools.search("酒店住宿上限")
