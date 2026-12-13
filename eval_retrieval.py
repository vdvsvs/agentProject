"""Measure retrieval ranking and local diagnostics on fictional fixtures."""

import argparse
import hashlib
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from eval_answers import EVALUATION_DIR, _load_cases
from vector_search import MODEL_NAME, add_retrieval_arguments, load_tools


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


def evaluate_case(case, results, chunks_by_id, top_k=5):
    spans = case["relevant_spans"]
    covered, relevant_ranks, ranked = set(), [], []
    for rank, result in enumerate(results[:top_k], start=1):
        chunk = chunks_by_id.get((str(result["path"]), int(result["chunk_id"])))
        matched = [
            index for index, span in enumerate(spans)
            if chunk is not None and span_overlap_ratio(chunk, span) >= 0.5
        ]
        if matched:
            relevant_ranks.append(rank)
            covered.update(matched)
        ranked.append({
            "path": result["path"], "chunk_id": result["chunk_id"],
            "score": result.get("score"), "matched_gold_spans": matched,
        })
    precision = len(relevant_ranks) / top_k if top_k else 0.0
    recall = len(covered) / len(spans) if spans else None
    reciprocal_rank = 1 / relevant_ranks[0] if relevant_ranks else (0.0 if spans else None)
    return {
        "id": case["id"], "category": case["category"], "question": case["question"],
        "relevant_spans": spans, "retrieved": ranked,
        f"precision_at_{top_k}": round(precision, 6),
        f"recall_at_{top_k}": round(recall, 6) if recall is not None else None,
        "mrr": round(reciprocal_rank, 6) if reciprocal_rank is not None else None,
        "no_answer_false_positive": bool(results) if not spans else None,
    }


def validate_span_cases(cases, documents_dir):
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


def sha256_corpus(directory):
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*.md")):
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return digest.hexdigest()


# Kept for existing callers and tests.
validate_cases = validate_span_cases


def ranking_metrics(found, expected_sources, top_k):
    expected = {tuple(source) for source in expected_sources}
    ranked = [(item["path"], item["chunk_id"]) for item in found[:top_k]]
    if not expected:
        return {"recall_at_k": None, "mrr_at_k": None, "ndcg_at_k": None,
                "no_answer_false_positive": bool(ranked), "passed": not ranked}
    hits = [source in expected for source in ranked]
    dcg = sum(hit / math.log2(rank + 1) for rank, hit in enumerate(hits, 1))
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(top_k, len(expected)) + 1))
    return {
        "recall_at_k": len(expected.intersection(ranked)) / len(expected),
        "mrr_at_k": next((1 / rank for rank, hit in enumerate(hits, 1) if hit), 0),
        "ndcg_at_k": dcg / ideal, "no_answer_false_positive": None,
        "passed": expected.issubset(ranked),
    }


def summarize(cases):
    runs = [run for case in cases for run in case["runs"]]
    answerable = [run["metrics"] for run in runs if run["metrics"]["recall_at_k"] is not None]
    no_answer = [run["metrics"] for run in runs if run["metrics"]["no_answer_false_positive"] is not None]
    elapsed = [run["elapsed_ms"] for run in runs]
    return {
        "case_count": len(cases), "measured_queries": len(runs),
        "passed_cases": sum(all(run["metrics"]["passed"] for run in case["runs"]) for case in cases),
        "answerable_queries": len(answerable), "no_answer_queries": len(no_answer),
        **{key: round(statistics.mean(row[key] for row in answerable), 6) if answerable else None
           for key in ("recall_at_k", "mrr_at_k", "ndcg_at_k")},
        "full_evidence_rate": statistics.mean(row["passed"] for row in answerable) if answerable else None,
        "no_answer_false_positive_rate": (
            statistics.mean(row["no_answer_false_positive"] for row in no_answer) if no_answer else None
        ),
        "latency_ms": {
            "p50": round(statistics.median(elapsed), 3),
            "p95": round(statistics.quantiles(elapsed, n=100, method="inclusive")[94], 3)
            if len(elapsed) > 1 else elapsed[0],
        },
    }


def evaluate_mode(tools, cases, top_k, repeats, warmup):
    rows = []
    for case in cases:
        for _ in range(warmup):
            tools.search(case["question"], limit=top_k)
        runs = []
        for _ in range(repeats):
            trace, started = [], perf_counter()
            found = tools._search(case["question"], limit=top_k, trace=trace)
            runs.append({
                "elapsed_ms": round((perf_counter() - started) * 1000, 3),
                "stages": trace,
                "metrics": ranking_metrics(found, case["expected_sources"], top_k),
            })
        rows.append({"id": case["id"], "category": case["category"],
                     "expected_sources": case["expected_sources"], "runs": runs})
    return {
        "summary": summarize(rows), "cases": rows,
        "by_category": {category: summarize([row for row in rows if row["category"] == category])
                        for category in sorted({row["category"] for row in rows})},
    }


def evaluate_span_mode(tools, cases, top_k):
    rows = []
    for case in cases:
        started = perf_counter()
        results = tools.search(case["question"], limit=top_k)
        row = evaluate_case(case, results, tools.by_id, top_k)
        row["query_latency_ms"] = round((perf_counter() - started) * 1000, 3)
        rows.append(row)
        print(
            f"{case['id']} | P@{top_k}={row[f'precision_at_{top_k}']} "
            f"| Recall={row[f'recall_at_{top_k}']} | MRR={row['mrr']} "
            f"| {row['query_latency_ms']:.2f} ms",
            flush=True,
        )
    answerable = [row for row in rows if row["relevant_spans"]]
    no_answer = [row for row in rows if not row["relevant_spans"]]
    precision_key, recall_key = f"precision_at_{top_k}", f"recall_at_{top_k}"
    metrics = {
        precision_key: round(statistics.mean(row[precision_key] for row in answerable), 6)
        if answerable else None,
        recall_key: round(statistics.mean(row[recall_key] for row in answerable), 6)
        if answerable else None,
        "mrr": round(statistics.mean(row["mrr"] for row in answerable), 6) if answerable else None,
        "no_answer_false_positive_rate": round(
            statistics.mean(row["no_answer_false_positive"] for row in no_answer), 6
        ) if no_answer else None,
        "mean_query_latency_ms": round(statistics.mean(row["query_latency_ms"] for row in rows), 3),
    }
    return rows, metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_retrieval_arguments(parser)
    parser.add_argument("--suite", choices=("regression", "challenge", "spans"), default="regression",
                        help="Use diagnostic cases or the source-span chunking benchmark")
    parser.add_argument("--compare", action="store_true", help="Run keyword, BM25, vector and hybrid")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--case", action="append")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    parser.add_argument("--output", type=Path, default=Path(f"output/evaluation/retrieval-{stamp}.json"))
    args = parser.parse_args()
    if args.top_k < 1 or args.repeats < 1 or args.warmup < 0:
        parser.error("Require --top-k >= 1, --repeats >= 1 and --warmup >= 0")

    suite_dir = EVALUATION_DIR if args.suite == "regression" else EVALUATION_DIR / "challenge"
    args.docs = EVALUATION_DIR / "docs" if args.suite == "spans" else suite_dir / "docs"
    if args.output.resolve().is_relative_to(args.docs.resolve()) or args.output.exists():
        parser.error("Choose a new report filename outside the read-only document directory")
    cases_path = EVALUATION_DIR / "retrieval_cases.json" if args.suite == "spans" else suite_dir / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if args.suite == "spans":
        validate_span_cases(cases, args.docs)
        if args.case:
            unknown = set(args.case) - {case["id"] for case in cases}
            if unknown:
                parser.error(f"Unknown evaluation case ID: {sorted(unknown)[0]}")
            cases = [case for case in cases if case["id"] in args.case]
    else:
        cases = _load_cases(suite_dir)
        if args.case:
            unknown = set(args.case) - {case["id"] for case in cases}
            if unknown:
                parser.error(f"Unknown evaluation case ID: {sorted(unknown)[0]}")
            cases = [case for case in cases if case["id"] in args.case]
    corpus_digest = hashlib.sha256()
    for path in sorted(args.docs.glob("*.md")):
        corpus_digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(), "remote": False,
        "corpus_sha256": corpus_digest.hexdigest(),
        "cases_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "search_mode": args.search_mode, "suite": args.suite,
        "chunk_size": args.chunk_size, "chunk_overlap": args.chunk_overlap,
        "top_k": args.top_k,
        "selected_cases": [case["id"] for case in cases],
        "implementation_sha256": {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("demo_agent.py", "knowledge_agent.py", "vector_search.py",
                         "bm25_search.py", "eval_answers.py", "eval_retrieval.py")
        },
    }
    if args.suite != "spans":
        report.update({
            "repeats": args.repeats, "warmup_per_case": args.warmup,
            "min_similarity": args.min_similarity,
            "embedding_model": MODEL_NAME if args.compare or args.search_mode in ("vector", "hybrid") else None,
        })

    modes = ("keyword", "bm25", "vector", "hybrid") if args.compare else (args.search_mode,)
    report["modes"] = {}
    failed = False
    for mode in modes:
        args.search_mode = mode
        started = perf_counter()
        tools = load_tools(args)
        startup = round((perf_counter() - started) * 1000, 3)
        try:
            if args.suite == "spans":
                rows, metrics = evaluate_span_mode(tools, cases, args.top_k)
                result = {"metrics": metrics, "cases": rows, "startup_ms": startup}
            else:
                result = evaluate_mode(tools, cases, args.top_k, args.repeats, args.warmup)
                result["startup_ms"] = startup
                failed |= result["summary"]["passed_cases"] != len(cases)
            report["modes"][mode] = result
        finally:
            client = getattr(tools, "client", None)
            if client is not None:
                client.close()

    if args.suite == "spans" and not args.compare:
        mode_result = report["modes"].pop(args.search_mode)
        report.pop("modes")
        report.update(mode_result)
        report["index_build_seconds"] = round(mode_result["startup_ms"] / 1000, 3)
        report["annotation_unit"] = "path + inclusive original Python character offsets"
        report["relevance_rule"] = (
            "same path and overlap / min(chunk length, gold span length) >= 0.5"
        )
        report["case_count"] = len(cases)
        report["answerable_case_count"] = sum(bool(case["relevant_spans"]) for case in cases)
        report["no_answer_case_count"] = sum(not case["relevant_spans"] for case in cases)
        report["answerable_query_metric_population"] = True
        report.pop("startup_ms", None)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"Local diagnostics written: {args.output}; fictional regression corpus, not production accuracy")
    return int(failed)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
