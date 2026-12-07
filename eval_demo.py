"""Fixed, offline Top-3 source-hit baseline on fictional documents."""

import argparse
import sys
from pathlib import Path

from demo_agent import KnowledgeTools, SAMPLE_DIR
from vector_search import add_retrieval_arguments, load_tools

CASES = [
    ("密码连续输错会怎样", "accounts.md"),
    ("忘记密码如何重置", "accounts.md"),
    ("重置链接有效期多久", "accounts.md"),
    ("请假提前多久提交", "leave.md"),
    ("突发病假何时补交", "leave.md"),
    ("哪里看年假余额", "leave.md"),
    ("差旅报销需要哪些材料", "expenses.md"),
    ("报销何时打款", "expenses.md"),
    ("大额采购报销需要什么", "expenses.md"),
    ("普通工单多久响应", "support.md"),
    ("安全事件该联系谁", "support.md"),
    ("支持工作时间是什么", "support.md"),
    ("公司停车费是多少", None),
    ("食堂周末是否营业", None),
    ("允许携带宠物上班吗", None),
]

SEMANTIC_CASES = [
    ("登录口令想不起来了怎么办", "accounts.md"),
    ("出差垫付的钱怎样拿回来", "expenses.md"),
    ("身体不舒服没法到岗如何处理", "leave.md"),
    ("遇到技术故障怎样找人帮忙", "support.md"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare retrieval on fixed fictional cases")
    parser.add_argument("--docs", type=Path, default=SAMPLE_DIR)
    add_retrieval_arguments(parser)
    args = parser.parse_args()
    tools = load_tools(args)
    hits = 0
    false_matches = 0
    failures = 0
    for question, expected in CASES:
        paths = [item["path"] for item in tools.search(question, limit=3)]
        hit = expected in paths if expected else not paths
        failures += not hit
        if expected:
            hits += hit
        else:
            false_matches += bool(paths)
        print(f"{'PASS' if hit else 'FAIL'} | {question} | {paths}")
    print(f"Top-3 source hits: {hits}/12; no-answer false matches: {false_matches}/3")
    baseline = KnowledgeTools(
        args.docs, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap
    )
    semantic_hits = baseline_hits = 0
    for question, expected in SEMANTIC_CASES:
        found = expected in [item["path"] for item in tools.search(question, limit=3)]
        original = expected in [item["path"] for item in baseline.search(question, limit=3)]
        if args.search_mode in ("vector", "hybrid"):
            failures += not found
        semantic_hits += found
        baseline_hits += original
        label = "PASS" if found else "BASELINE" if args.search_mode in ("keyword", "bm25") else "FAIL"
        print(f"{label} | paraphrase: {question} | keyword={original}")
    print(f"Paraphrase source hits: {semantic_hits}/4; keyword baseline: {baseline_hits}/4")
    if args.search_mode != "keyword":
        tools.client.close() if hasattr(tools, "client") else None
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
