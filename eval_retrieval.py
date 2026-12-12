"""Measure ranking quality and collect local diagnostics on fictional fixtures."""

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
        "ndcg_at_k": dcg / ideal,
        "no_answer_false_positive": None, "passed": expected.issubset(ranked),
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
            trace = []
            started = perf_counter()
            found = tools._search(case["question"], limit=top_k, trace=trace)
            elapsed_ms = round((perf_counter() - started) * 1000, 3)
            runs.append({
                "elapsed_ms": elapsed_ms, "stages": trace,
                "metrics": ranking_metrics(found, case["expected_sources"], top_k),
            })
        rows.append({"id": case["id"], "category": case["category"],
                     "expected_sources": case["expected_sources"], "runs": runs})
    return {
        "summary": summarize(rows), "cases": rows,
        "by_category": {category: summarize([row for row in rows if row["category"] == category])
                        for category in sorted({row["category"] for row in rows})},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_retrieval_arguments(parser)
    parser.add_argument("--suite", choices=("regression", "challenge"), default="regression",
                        help="Use the original cases or the additional fictional challenge cases")
    parser.add_argument("--compare", action="store_true", help="Run keyword, vector and hybrid retrieval")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=3, help="Measured queries per case")
    parser.add_argument("--warmup", type=int, default=1, help="Unmeasured queries per case")
    parser.add_argument("--case", action="append", help="Select a case ID; repeat for several cases")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    parser.add_argument("--output", type=Path, default=Path(f"output/evaluation/retrieval-{stamp}.json"))
    args = parser.parse_args()
    if args.top_k < 1 or args.repeats < 1 or args.warmup < 0:
        parser.error("Require --top-k >= 1, --repeats >= 1 and --warmup >= 0")
    suite_dir = EVALUATION_DIR if args.suite == "regression" else EVALUATION_DIR / "challenge"
    args.docs = suite_dir / "docs"
    if args.output.resolve().is_relative_to(args.docs.resolve()):
        parser.error("Store reports outside the read-only document directory")
    if args.output.exists():
        parser.error("Choose a new report filename to preserve previous results")
    cases = _load_cases(suite_dir)
    if args.case:
        if set(args.case) - {case["id"] for case in cases}:
            parser.error("Unknown evaluation case ID")
        cases = [case for case in cases if case["id"] in args.case]
    digest = hashlib.sha256()
    for path in sorted(args.docs.glob("*.md")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(), "remote": False,
        "corpus_sha256": digest.hexdigest(),
        "cases_sha256": hashlib.sha256((suite_dir / "cases.json").read_bytes()).hexdigest(),
        "implementation_sha256": {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("demo_agent.py", "knowledge_agent.py", "vector_search.py",
                         "eval_answers.py", "eval_retrieval.py")
        },
        "top_k": args.top_k, "repeats": args.repeats, "warmup_per_case": args.warmup,
        "min_similarity": args.min_similarity,
        "embedding_model": MODEL_NAME if args.compare or args.search_mode != "keyword" else None,
        "selected_cases": [case["id"] for case in cases], "modes": {},
    }
    modes = ("keyword", "vector", "hybrid") if args.compare else (args.search_mode,)
    for mode in modes:
        args.search_mode = mode
        started = perf_counter()
        tools = load_tools(args)
        startup_ms = round((perf_counter() - started) * 1000, 3)
        try:
            result = evaluate_mode(tools, cases, args.top_k, args.repeats, args.warmup)
        finally:
            if mode != "keyword":
                tools.client.close()
        result["startup_ms"] = startup_ms
        report["modes"][mode] = result
        summary = result["summary"]
        print(f"{mode}: {summary['passed_cases']}/{summary['case_count']} cases; "
              f"Recall@{args.top_k}={summary['recall_at_k']}; MRR={summary['mrr_at_k']}; "
              f"nDCG={summary['ndcg_at_k']}; no-answer FP={summary['no_answer_false_positive_rate']}; "
              f"p95={summary['latency_ms']['p95']}ms", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"Local diagnostics written: {args.output}; fictional regression corpus, not production accuracy")
    return int(any(result["summary"]["passed_cases"] != len(cases) for result in report["modes"].values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
