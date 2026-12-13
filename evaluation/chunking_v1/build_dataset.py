"""Build a synthetic long-paragraph corpus for chunk parameter experiments."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FACTS = [
    ("饮水设备滤芯每运行六个月安排一次更换。", "饮水设备的滤芯多久更换？", "滤芯运行多长时间后需要替换？"),
    ("报告公共区域照明故障时应提供楼栋和房间号。", "公共照明坏了，报修时要给出什么信息？", "报告楼道灯故障应说明哪些位置？"),
    ("失物招领物品最多保管四十五天。", "失物招领物品最长保留几天？", "捡到的东西在招领处会存放多久？"),
    ("维修工单编号格式为 FAC 加六位数字。", "设施维修工单的编号格式是什么？", "怎样识别维修工单编号？"),
    ("应急发电机每月第一个星期三进行空载检查。", "发电机每月何时做空载检查？", "应急电源多久检查一次，安排在什么时候？"),
]
FILLER = "巡检记录第{number:03d}项：设备运行正常，当前无需安排维护。"
NO_ANSWER = [
    "电梯应急电话是多少？",
    "地下蓄水池的设计容量是多少立方米？",
]


def write_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_dataset(root=ROOT):
    root = Path(root)
    docs_dir = root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    parts = ["# 综合设施操作手册（切片实验合成资料）"]
    filler_number = 1
    for quote, _direct, _paraphrase in FACTS:
        parts.extend(
            FILLER.format(number=filler_number + offset)
            for offset in range(42)
        )
        filler_number += 42
        parts.append(quote)
    parts.extend(
        FILLER.format(number=filler_number + offset)
        for offset in range(24)
    )
    content = " ".join(parts) + "\n"
    document_path = docs_dir / "facilities_manual.md"
    document_path.write_text(content, encoding="utf-8")

    cases = []
    spans = []
    cursor = 0
    for quote, direct, paraphrase in FACTS:
        start = content.index(quote, cursor)
        end = start + len(quote) - 1
        spans.append({
            "path": "facilities_manual.md",
            "start": start,
            "end": end,
            "quote": quote,
        })
        cursor = end + 1
        index = len(spans) - 1
        cases.extend([
            {
                "id": f"fact_{index + 1:02d}_direct",
                "category": "fact",
                "question": direct,
                "relevant_spans": [spans[index]],
            },
            {
                "id": f"fact_{index + 1:02d}_paraphrase",
                "category": "paraphrase",
                "question": paraphrase,
                "relevant_spans": [spans[index]],
            },
        ])

    cases.extend([
        {
            "id": "multi_01",
            "category": "multi_span",
            "question": "滤芯更换周期和发电机空载检查时间分别是什么？",
            "relevant_spans": [spans[0], spans[4]],
        },
        {
            "id": "multi_02",
            "category": "multi_span",
            "question": "照明故障报修要提供什么，工单编号是什么格式？",
            "relevant_spans": [spans[1], spans[3]],
        },
    ])
    cases.extend({
        "id": f"no_answer_{index + 1:02d}",
        "category": "no_answer",
        "question": question,
        "relevant_spans": [],
    } for index, question in enumerate(NO_ANSWER))

    cases_path = root / "cases.json"
    write_json(cases_path, cases)
    manifest = {
        "dataset_id": "synthetic_chunking_v1",
        "version": "1.0.0",
        "data_kind": "synthetic",
        "purpose": "chunk-size and overlap implementation experiment only",
        "document_count": 1,
        "case_count": len(cases),
        "chunking_note": "One long paragraph intentionally exceeds every tested chunk size.",
        "sha256": {
            "corpus": sha256(document_path),
            "cases": sha256(cases_path),
        },
    }
    write_json(root / "manifest.json", manifest)
    return docs_dir, cases_path


if __name__ == "__main__":
    dataset_docs, dataset_cases = build_dataset()
    print(f"Documents: {dataset_docs}")
    print(f"Cases: {dataset_cases}")
