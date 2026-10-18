"""Turn a saved fictional-corpus answer report into a human review worksheet."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new worksheet filename to preserve previous review records")
    raw = args.report.read_bytes()
    report = json.loads(raw)
    if not report["remote"]:
        parser.error("Human answer review requires a remote answer report")
    lines = ["# 回答逐题验收表", "", f"报告文件：`{args.report.name}`", "",
             f"报告 SHA-256：`{hashlib.sha256(raw).hexdigest()}`", "",
             f"模型：`{report['model']}`；运行时间：`{report['created_at']}`。", "",
             "本表为助手整理的核对材料；自动检查与助手复核均不代表交付方已签字。", "",
             "验收人：________　验收日期：________　最终结论：________", ""]
    for case in report["cases"]:
        lines += [f"## {case['id']}", "", f"问题：{case['question']}", "",
                  f"参考结论：{case['reference']}", "", f"核对重点：{case['review']}", "",
                  f"自动检查：{'通过' if not case['checks'] else json.dumps(case['checks'], ensure_ascii=False)}", "",
                  "实际回答：", "", "```text", case.get("answer", "未生成回答"), "```", "",
                  "实际读取片段：", ""]
        for source in case.get("sources", []):
            lines += [f"`{source['path']} | chunk {source['chunk_id']} | "
                      f"chars {source['start']}-{source['end']}`", "", "```text",
                      source["content"], "```", ""]
        lines += ["人工结论：□ 通过　□ 需修改　□ 无法判断", "",
                  "备注：________________________________________________", ""]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(f"Review worksheet written: {args.output}; human acceptance remains pending")


if __name__ == "__main__":
    main()
