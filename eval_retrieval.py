"""Span-annotated retrieval benchmark, stable across chunk-size experiments."""

import argparse
import hashlib
import json
import math
import os
import platform
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from vector_search import (
    MODEL_NAME,
    MODEL_REVISION,
    add_retrieval_arguments,
    load_tools,
)

ROOT = Path(__file__).resolve().parent
EVALUATION_DIR = ROOT / "evaluation"
TOP_K = 5


def percentile_nearest_rank(values, percentile=0.95):
    """Return the nearest-rank percentile for a non-empty numeric sequence."""
    if not values:
        raise ValueError("values must not be empty")
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1]


def directory_size_bytes(directory):
    """Return the total size of files under a directory, or None if absent."""
    if not directory.is_dir():
        return None
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


def chunk_statistics(chunks):
    lengths = [len(str(chunk["content"])) for chunk in chunks]
    intervals = defaultdict(list)
    total_source_chars = 0
    for chunk in chunks:
        path = str(chunk.get("path", ""))
        start, end = int(chunk["start"]), int(chunk["end"])
        intervals[path].append((start, end))
        total_source_chars += end - start + 1
    unique_source_chars = 0
    for spans in intervals.values():
        ordered = sorted(spans)
        current_start, current_end = ordered[0]
        for start, end in ordered[1:]:
            if start <= current_end + 1:
                current_end = max(current_end, end)
            else:
                unique_source_chars += current_end - current_start + 1
                current_start, current_end = start, end
        unique_source_chars += current_end - current_start + 1
    repeated_chars = total_source_chars - unique_source_chars
    return {
        "chunk_count": len(lengths),
        "average_chunk_length_chars": round(
            sum(lengths) / len(lengths), 3
        ) if lengths else 0.0,
        "overlap_redundancy_ratio": round(
            repeated_chars / total_source_chars, 6
        ) if total_source_chars else 0.0,
    }


def span_overlap_ratio(chunk, span):
    """Return overlap divided by the shorter of candidate and gold span."""
    if chunk["path"] != span["path"]:
        return 0.0
    start = max(int(chunk["start"]), int(span["start"]))
    end = min(int(chunk["end"]), int(span["end"]))
    overlap = max(0, end - start + 1)
    if not overlap:
        return 0.0
    chunk_length = int(chunk["end"]) - int(chunk["start"]) + 1
    span_length = int(span["end"]) - int(span["start"]) + 1
    return overlap / min(chunk_length, span_length)


def evaluate_case(case, results, chunks_by_id, top_k=TOP_K):
    spans = case["relevant_spans"]
    covered = set()
    relevant_ranks = []
    ranked = []
    matched_counts = Counter()

    for rank, result in enumerate(results[:top_k], start=1):
        chunk = chunks_by_id.get((str(result["path"]), int(result["chunk_id"])))
        matched = []
        if chunk is not None:
            matched = [
                index for index, span in enumerate(spans)
                if span_overlap_ratio(chunk, span) >= 0.5
            ]
        if matched:
            relevant_ranks.append(rank)
            covered.update(matched)
            matched_counts.update(matched)
        ranked.append({
            "path": result["path"],
            "chunk_id": result["chunk_id"],
            "score": result.get("score"),
            "matched_gold_spans": matched,
        })

    precision = len(relevant_ranks) / top_k if top_k else 0.0
    recall = len(covered) / len(spans) if spans else None
    reciprocal_rank = 1 / relevant_ranks[0] if relevant_ranks else (0.0 if spans else None)
    no_answer_false_positive = bool(results) if not spans else None
    return {
        "id": case["id"],
        "category": case["category"],
        "question": case["question"],
        "relevant_spans": spans,
        "retrieved": ranked,
        f"precision_at_{top_k}": round(precision, 6),
        f"recall_at_{top_k}": round(recall, 6) if recall is not None else None,
        "mrr": round(reciprocal_rank, 6) if reciprocal_rank is not None else None,
        "no_answer_false_positive": no_answer_false_positive,
        f"duplicate_relevant_candidates_at_{top_k}": sum(
            count - 1 for count in matched_counts.values() if count > 1
        ),
    }


def sha256_corpus(directory):
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*.md")):
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return digest.hexdigest()


def validate_cases(cases, documents_dir):
    documents = {
        path.name: path.read_text(encoding="utf-8")
        for path in documents_dir.glob("*.md")
    }
    identifiers = [case["id"] for case in cases]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate retrieval benchmark case IDs")
    for case in cases:
        if not case["question"].strip():
            raise ValueError(f"Empty question: {case['id']}")
        for span in case["relevant_spans"]:
            content = documents.get(span["path"])
            if content is None or not (0 <= span["start"] <= span["end"] < len(content)):
                raise ValueError(f"Invalid source span: {case['id']}")
            if content[span["start"]:span["end"] + 1] != span.get("quote"):
                raise ValueError(f"Source quote does not match annotated offsets: {case['id']}")
    return documents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("output/evaluation/retrieval-benchmark.json"),
    )
    parser.add_argument("--cases", type=Path, default=EVALUATION_DIR / "retrieval_cases.json")
    parser.add_argument("--docs-dir", type=Path, default=EVALUATION_DIR / "docs")
    parser.add_argument("--top-k", type=int, default=TOP_K)
    add_retrieval_arguments(parser)
    args = parser.parse_args()
    if args.top_k <= 0:
        parser.error("--top-k must be a positive integer")

    cases_path = args.cases.resolve()
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    docs_dir = args.docs_dir.resolve()
    validate_cases(cases, docs_dir)

    args.docs = docs_dir
    build_started = perf_counter()
    tools = load_tools(args)
    index_build_seconds = perf_counter() - build_started
    rows = []
    try:
        for case in cases:
            started = perf_counter()
            results = tools.search(case["question"], limit=args.top_k)
            elapsed_ms = (perf_counter() - started) * 1000
            row = evaluate_case(case, results, tools.by_id, args.top_k)
            row["query_latency_ms"] = round(elapsed_ms, 3)
            rows.append(row)
            print(
                f"{case['id']} | P@{args.top_k}={row[f'precision_at_{args.top_k}']} "
                f"| Recall={row[f'recall_at_{args.top_k}']} | MRR={row['mrr']} "
                f"| {elapsed_ms:.2f} ms",
                flush=True,
            )
    finally:
        client = getattr(tools, "client", None)
        if client is not None:
            client.close()

    answerable = [row for row in rows if row["relevant_spans"]]
    no_answer = [row for row in rows if not row["relevant_spans"]]
    precision_key = f"precision_at_{args.top_k}"
    recall_key = f"recall_at_{args.top_k}"
    metrics = {
        precision_key: round(
            sum(row[precision_key] for row in answerable) / len(answerable), 6
        ) if answerable else None,
        recall_key: round(
            sum(row[recall_key] for row in answerable) / len(answerable), 6
        ) if answerable else None,
        "mrr": round(
            sum(row["mrr"] for row in answerable) / len(answerable), 6
        ) if answerable else None,
        "mean_duplicate_relevant_candidates_at_top_k": round(
            sum(
                row[f"duplicate_relevant_candidates_at_{args.top_k}"]
                for row in answerable
            ) / len(answerable), 6
        ) if answerable else None,
        "no_answer_false_positive_rate": round(
            sum(row["no_answer_false_positive"] for row in no_answer) / len(no_answer), 6
        ) if no_answer else None,
        "mean_query_latency_ms": round(
            sum(row["query_latency_ms"] for row in rows) / len(rows), 3
        ),
        "p95_query_latency_ms": round(
            percentile_nearest_rank([row["query_latency_ms"] for row in rows]), 3
        ),
        "index_build_seconds": round(index_build_seconds, 3),
        "persistent_index_size_bytes": (
            directory_size_bytes(args.index_dir)
            if args.search_mode in ("vector", "hybrid") else None
        ),
    }
    metrics.update(chunk_statistics(tools.chunks))
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_sha256": sha256_corpus(docs_dir),
        "cases_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "search_mode": args.search_mode,
        "bm25_parameters": {
            "k1": args.bm25_k1,
            "b": args.bm25_b,
            "min_score": args.bm25_min_score,
            "expand_synonyms": args.bm25_expand_synonyms,
        } if args.search_mode == "bm25" else None,
        "runtime_environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "logical_cpu_count": os.cpu_count(),
            "virtual_environment": sys.prefix != sys.base_prefix,
            "embedding_model": (
                MODEL_NAME
                if args.search_mode in ("vector", "hybrid") else None
            ),
            "embedding_model_revision": (
                MODEL_REVISION
                if args.search_mode in ("vector", "hybrid") else None
            ),
            "embedding_runtime": (
                "FastEmbed/ONNX CPU"
                if args.search_mode in ("vector", "hybrid") else None
            ),
            "fastembed_version": getattr(
                sys.modules.get("fastembed"), "__version__", None
            ),
            "onnxruntime_version": getattr(
                sys.modules.get("onnxruntime"), "__version__", None
            ),
            "persistent_index_size_scope": (
                "total bytes under --index-dir"
                if args.search_mode in ("vector", "hybrid")
                else "not applicable: keyword and BM25 keep indexes in memory"
            ),
        },
        "chunk_size": args.chunk_size,
        "chunk_overlap": args.chunk_overlap,
        "top_k": args.top_k,
        "annotation_unit": "path + inclusive original Python character offsets",
        "relevance_rule": "same path and overlap / min(chunk length, gold span length) >= 0.5",
        "case_count": len(rows),
        "answerable_case_count": len(answerable),
        "no_answer_case_count": len(no_answer),
        "answerable_query_metric_population": True,
        "metrics": metrics,
        "cases": rows,
        "limitations": [
            "The corpus is fictional and small; this is an implementation benchmark, not production accuracy.",
            "The 14 newly authored queries are a query holdout, but the underlying fictional corpus has appeared in earlier project evaluation.",
            "Run every retrieval mode with the same corpus, chunk configuration, top_k and cases before comparing metrics.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Report: {args.output}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
