"""Evaluate exact excerpts and answer checks on a separate fictional corpus."""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from agent_tools import CITATION, EvidenceTools, answer_body, cited_sources, has_malformed_citation
from demo_agent import KnowledgeTools
from knowledge_agent import get_model_api_key, load_model_config
from vector_search import add_retrieval_arguments, load_tools

EVALUATION_DIR = Path(__file__).with_name("evaluation")


def load_cases():
    return _load_cases(EVALUATION_DIR)


def _load_cases(directory):
    cases = json.loads((directory / "cases.json").read_text(encoding="utf-8"))
    tools = KnowledgeTools(directory / "docs")
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Duplicate evaluation case IDs")
    for case in cases:
        for source in case["expected_sources"]:
            if tuple(source) not in tools.by_id:
                raise ValueError(f"Unknown expected excerpt: {case['id']}")
        for pattern in case["required"] + case["forbidden"]:
            re.compile(pattern)
    return cases


def check_answer(case, answer, sources):
    # The application's source appendix is not a citation written by the model.
    body = answer_body(answer)
    citations = cited_sources(body)
    actual = {(source["path"], source["chunk_id"]) for source in sources}
    expected = {tuple(source) for source in case["expected_sources"]}
    errors = []
    if has_malformed_citation(body):
        errors.append("malformed_citation")
    if citations - actual:
        errors.append("unread_or_invented_citation")
    if expected - citations:
        errors.append("missing_expected_citation")
    if expected - actual:
        errors.append("missing_expected_read")
    facts = CITATION.sub("", body)
    for pattern in case["required"]:
        if not re.search(pattern, facts):
            errors.append(f"missing_fact: {pattern}")
    for pattern in case["forbidden"]:
        if re.search(pattern, facts):
            errors.append(f"forbidden_claim: {pattern}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-remote", action="store_true",
                        help="Send only evaluation/docs to the configured model")
    parser.add_argument("--output", type=Path, default=Path("output/evaluation/latest.json"))
    parser.add_argument("--case", action="append", help="Run only the given case ID; repeat to select several")
    add_retrieval_arguments(parser)
    args = parser.parse_args()
    cases = load_cases()
    if args.case:
        unknown = set(args.case) - {case["id"] for case in cases}
        if unknown:
            parser.error("Unknown evaluation case ID")
        cases = [case for case in cases if case["id"] in args.case]
    args.docs = EVALUATION_DIR / "docs"
    tools = load_tools(args)
    client = None
    config = None
    if args.allow_remote:
        from openai import OpenAI
        from graph_agent import run_graph_agent

        config = load_model_config()
        client = OpenAI(
            api_key=get_model_api_key(config["credential_name"]),
            base_url=config["base_url"], timeout=30, max_retries=0,
        )
    digest = hashlib.sha256()
    for path in sorted(args.docs.glob("*.md")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_sha256": digest.hexdigest(),
        "cases_sha256": hashlib.sha256((EVALUATION_DIR / "cases.json").read_bytes()).hexdigest(),
        "search_mode": args.search_mode, "min_similarity": args.min_similarity,
        "remote": args.allow_remote, "model": config["model"] if config else None,
        "manual_review": "pending", "cases": [],
        "selected_cases": [case["id"] for case in cases],
    }
    try:
        for case in cases:
            started = perf_counter()
            found = tools.search(case["question"], limit=5)
            retrieved = {(item["path"], item["chunk_id"]) for item in found}
            expected = {tuple(source) for source in case["expected_sources"]}
            retrieval_ok = expected <= retrieved if expected else not retrieved
            row = {
                "id": case["id"], "question": case["question"],
                "expected_sources": case["expected_sources"],
                "retrieved_sources": sorted(retrieved), "retrieval_ok": retrieval_ok,
                "reference": case["reference"], "review": case["review"],
                "checks": [] if retrieval_ok else ["retrieval_miss_or_false_match"],
            }
            if client is not None:
                evidence = EvidenceTools(tools)
                try:
                    answer = run_graph_agent(case["question"], evidence, client, config["model"])
                except Exception as error:
                    # Never persist provider messages that might contain credentials.
                    row["checks"] = [f"model_error: {type(error).__name__}"]
                else:
                    sources = list(evidence.read_sources.values())
                    row.update(answer=answer, sources=sources,
                               checks=check_answer(case, answer, sources))
            row["elapsed_seconds"] = round(perf_counter() - started, 3)
            report["cases"].append(row)
            print(f"{'FAIL' if row['checks'] else 'PASS'} | {case['id']} | {row['checks']}", flush=True)
    finally:
        if client is not None:
            client.close()
        client_index = getattr(tools, "client", None)
        if client_index is not None:
            client_index.close()
    report["passed"] = sum(not row["checks"] for row in report["cases"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Checks passed: {report['passed']}/{len(cases)}; manual review pending; report: {args.output}")
    return int(report["passed"] != len(cases))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
