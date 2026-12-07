"""Tests for source-span based retrieval metrics."""

from eval_retrieval import evaluate_case, span_overlap_ratio


def test_span_overlap_is_independent_of_chunk_id():
    span = {"path": "doc.md", "start": 10, "end": 19}
    chunk = {"path": "doc.md", "start": 15, "end": 24}
    assert span_overlap_ratio(chunk, span) == 0.5
    assert span_overlap_ratio({**chunk, "path": "other.md"}, span) == 0.0


def test_retrieval_metrics_count_relevant_results_and_gold_spans():
    case = {
        "id": "two-facts",
        "category": "multi_span",
        "question": "two facts",
        "relevant_spans": [
            {"path": "doc.md", "start": 0, "end": 9},
            {"path": "doc.md", "start": 20, "end": 29},
        ],
    }
    chunks = {
        ("doc.md", 10): {"path": "doc.md", "start": 0, "end": 9, "content": "a"},
        ("doc.md", 11): {"path": "doc.md", "start": 20, "end": 29, "content": "b"},
        ("other.md", 12): {"path": "other.md", "start": 0, "end": 9, "content": "c"},
    }
    results = [
        {"path": "other.md", "chunk_id": 12},
        {"path": "doc.md", "chunk_id": 10},
        {"path": "doc.md", "chunk_id": 11},
    ]
    row = evaluate_case(case, results, chunks, top_k=5)
    assert row["precision_at_5"] == 0.4
    assert row["recall_at_5"] == 1.0
    assert row["mrr"] == 0.5


def test_no_answer_cases_report_false_positive():
    case = {
        "id": "none",
        "category": "no_answer",
        "question": "not here",
        "relevant_spans": [],
    }
    row = evaluate_case(case, [{"path": "doc.md", "chunk_id": 1}], {}, top_k=5)
    assert row["precision_at_5"] == 0.0
    assert row["recall_at_5"] is None
    assert row["mrr"] is None
    assert row["no_answer_false_positive"] is True



def test_gold_annotation_requires_matching_source_quote(tmp_path):
    from eval_retrieval import validate_cases

    (tmp_path / "doc.md").write_text("第一条规则。第二条规则。", encoding="utf-8")
    cases = [{
        "id": "quote",
        "question": "第二条规则是什么？",
        "relevant_spans": [{
            "path": "doc.md", "start": 6, "end": 10, "quote": "第二条规则"
        }],
    }]
    validate_cases(cases, tmp_path)
    cases[0]["relevant_spans"][0]["quote"] = "第一条规则"
    try:
        validate_cases(cases, tmp_path)
    except ValueError as error:
        assert "quote" in str(error)
    else:
        raise AssertionError("Changed source quote must invalidate the gold annotation")
