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


def test_independent_dataset_builds_valid_dev_and_test_splits():
    import hashlib
    import json
    from pathlib import Path
    from evaluation.independent_v1.build_dataset import build
    from eval_retrieval import validate_cases

    root = Path(__file__).parent / "evaluation" / "independent_v1"
    build()
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["data_kind"] == "synthetic"
    assert manifest["counts"]["cases_total"] == 54
    assert manifest["counts"]["cases_dev"] + manifest["counts"]["cases_test"] == 54
    assert manifest["counts"]["cases_dev"] == 28
    assert manifest["counts"]["cases_test"] == 26
    for split in ("dev", "test"):
        path = root / f"cases_{split}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest["sha256"][path.name]
    assert len((root / "docs" / "facilities_manual.md").read_text(
        encoding="utf-8"
    )) > 1000
    for split in ("dev", "test"):
        cases = json.loads(
            (root / f"cases_{split}.json").read_text(encoding="utf-8")
        )
        validate_cases(cases, root / "docs")
        assert all(case["split"] == split for case in cases)


def test_nearest_rank_p95_and_index_directory_size(tmp_path):
    from eval_retrieval import directory_size_bytes, percentile_nearest_rank

    assert percentile_nearest_rank([1, 2, 3, 4, 5]) == 5
    assert percentile_nearest_rank([9]) == 9
    (tmp_path / "one.bin").write_bytes(b"123")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "two.bin").write_bytes(b"4567")
    assert directory_size_bytes(tmp_path) == 7
    assert directory_size_bytes(tmp_path / "missing") is None


def test_chunk_statistics_reports_count_and_mean_original_length():
    from eval_retrieval import chunk_statistics

    chunks = [
        {"content": "abc", "start": 0, "end": 2},
        {"content": "12345", "start": 3, "end": 7},
    ]
    assert chunk_statistics(chunks) == {
        "chunk_count": 2,
        "average_chunk_length_chars": 4.0,
        "overlap_redundancy_ratio": 0.0,
    }


def test_chunk_statistics_measures_repeated_source_characters():
    from eval_retrieval import chunk_statistics

    chunks = [
        {"path": "doc.md", "content": "0123456789", "start": 0, "end": 9},
        {"path": "doc.md", "content": "56789abcde", "start": 5, "end": 14},
    ]
    assert chunk_statistics(chunks)["overlap_redundancy_ratio"] == 0.25


def test_metrics_count_duplicate_candidates_for_the_same_gold_span():
    from eval_retrieval import evaluate_case

    case = {
        "id": "overlap",
        "category": "fact",
        "question": "fact",
        "relevant_spans": [{"path": "doc.md", "start": 5, "end": 9}],
    }
    chunks = {
        ("doc.md", 1): {"path": "doc.md", "start": 0, "end": 9, "content": "a"},
        ("doc.md", 2): {"path": "doc.md", "start": 5, "end": 14, "content": "b"},
    }
    results = [
        {"path": "doc.md", "chunk_id": 1},
        {"path": "doc.md", "chunk_id": 2},
    ]
    row = evaluate_case(case, results, chunks, top_k=2)
    assert row["duplicate_relevant_candidates_at_2"] == 1


def test_chunking_dataset_has_long_paragraphs_and_stable_span_labels(tmp_path):
    import hashlib
    import json
    from evaluation.chunking_v1.build_dataset import build_dataset
    from chunking import chunk_documents
    from eval_retrieval import validate_cases

    docs_dir, cases_path = build_dataset(tmp_path)
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    validate_cases(cases, docs_dir)
    content = (docs_dir / "facilities_manual.md").read_text(encoding="utf-8")
    document_path = docs_dir / "facilities_manual.md"
    assert hashlib.sha256(document_path.read_bytes()).hexdigest() == manifest["sha256"]["corpus"]
    assert hashlib.sha256(cases_path.read_bytes()).hexdigest() == manifest["sha256"]["cases"]
    chunks_500 = chunk_documents(
        [{"path": "facilities_manual.md", "content": content}],
        chunk_size=500,
        chunk_overlap=50,
    )
    chunks_1000 = chunk_documents(
        [{"path": "facilities_manual.md", "content": content}],
        chunk_size=1000,
        chunk_overlap=0,
    )
    assert len(cases) == 14
    assert len(content) > 4000
    assert len(chunks_500) > len(chunks_1000)
