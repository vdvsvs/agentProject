"""Build the versioned synthetic retrieval benchmark and its hash manifest."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = {
    "library.md": """# 图书馆设备管理（合成测试资料）

自助借阅机每日开放时间为 08:00 至 21:00。

读者证遗失后应在两个工作日内提交挂失申请。

阅览室座位连续离开超过三十分钟将释放给其他读者。

馆际互借图书的默认借阅期限为二十一天。
""",
    "laboratory.md": """# 实验室预约规则（合成测试资料）

普通实验台应至少提前一个工作日预约。

激光加工设备须由完成安全培训的人员操作。

预约取消应在开始时间前四小时完成。

实验室普通门禁开放时间为工作日 07:30 至 22:00。
""",
    "mobility.md": """# 校园交通与车辆（合成测试资料）

校内接驳车工作日每十五分钟发车一班。

自行车停放点位于北门外侧的蓝色棚区。

访客车辆须在到校前一天通过接待人登记。

夜间临时停车许可在次日 07:00 自动失效。
""",
    "media_center.md": """# 多媒体中心服务（合成测试资料）

录音间每次最多预约九十分钟。

借用摄像机须在服务台出示校园卡并填写设备单。

剪辑工作站的工程文件每日 23:00 自动清理。

多媒体中心咨询邮箱为 media-help@example.invalid。
""",
    "facilities_manual.md": (
        "# 综合设施操作手册（合成测试资料）\n\n"
        + "\n\n".join(
            f"第{i:03d}项巡检记录：设备状态正常，无需安排维护。"
            for i in range(1, 91)
        )
        + "\n\n饮水设备滤芯每运行六个月安排一次更换。\n\n"
        + "报告公共区域照明故障时应提供楼栋和房间号。\n\n"
        + "失物招领物品最多保管四十五天。\n\n"
        + "维修工单编号格式为 FAC 加六位数字。\n\n"
        + "应急发电机每月第一个星期三进行空载检查。\n"
    ),
}

# Each fact is (document, exact source sentence, direct question, paraphrased question).
FACTS = [
    ("library.md", "自助借阅机每日开放时间为 08:00 至 21:00。", "自助借阅机每天几点开放到几点？", "晚上九点以后还能使用自助借阅机吗？"),
    ("library.md", "读者证遗失后应在两个工作日内提交挂失申请。", "读者证丢失后多久内要申请挂失？", "校园卡遗失的挂失时限是多少个工作日？"),
    ("library.md", "阅览室座位连续离开超过三十分钟将释放给其他读者。", "离开座位多久会被释放？", "阅览室座位空置多长时间后会让别人使用？"),
    ("library.md", "馆际互借图书的默认借阅期限为二十一天。", "馆际互借的书默认能借多少天？", "从其他馆借来的书一般什么时候到期？"),
    ("laboratory.md", "普通实验台应至少提前一个工作日预约。", "预约普通实验台至少提前多久？", "今天想用普通实验台，最早何时申请？"),
    ("laboratory.md", "激光加工设备须由完成安全培训的人员操作。", "谁可以操作激光加工设备？", "使用激光设备需要满足什么资格？"),
    ("laboratory.md", "预约取消应在开始时间前四小时完成。", "实验预约最迟何时取消？", "距离预约开始还有多久时就不能取消了？"),
    ("laboratory.md", "实验室普通门禁开放时间为工作日 07:30 至 22:00。", "工作日实验室门禁几点关闭？", "周三晚上十点半还能刷普通门禁进入实验室吗？"),
    ("mobility.md", "校内接驳车工作日每十五分钟发车一班。", "工作日接驳车多久一班？", "上课日两班校车之间间隔多长？"),
    ("mobility.md", "自行车停放点位于北门外侧的蓝色棚区。", "自行车应该停在哪里？", "北门附近哪里可以停自行车？"),
    ("mobility.md", "访客车辆须在到校前一天通过接待人登记。", "访客开车来学校要提前多久登记？", "接待人最晚何时需要登记访客车辆？"),
    ("mobility.md", "夜间临时停车许可在次日 07:00 自动失效。", "夜间停车许可什么时候失效？", "临时停车证第二天几点不能再用？"),
    ("media_center.md", "录音间每次最多预约九十分钟。", "录音间一次最多能约多久？", "连续使用录音间的时长上限是多少？"),
    ("media_center.md", "借用摄像机须在服务台出示校园卡并填写设备单。", "借摄像机要办理哪些手续？", "去哪里借相机，需要带什么并填写什么？"),
    ("media_center.md", "剪辑工作站的工程文件每日 23:00 自动清理。", "剪辑工程文件每天几点删除？", "工作站上的项目文件会保留到什么时候？"),
    ("media_center.md", "多媒体中心咨询邮箱为 media-help@example.invalid。", "多媒体中心联系邮箱是什么？", "咨询录音室问题应该发邮件到哪个地址？"),
    ("facilities_manual.md", "饮水设备滤芯每运行六个月安排一次更换。", "饮水机滤芯多久更换一次？", "滤芯使用多长时间后会安排更换？"),
    ("facilities_manual.md", "报告公共区域照明故障时应提供楼栋和房间号。", "报修公共区域灯具要提供什么位置资料？", "提交照明故障时需要说明哪些地点信息？"),
    ("facilities_manual.md", "失物招领物品最多保管四十五天。", "捡到的物品最多保管几天？", "失物招领处会把东西留多久？"),
    ("facilities_manual.md", "维修工单编号格式为 FAC 加六位数字。", "维修单编号长什么样？", "如何识别设施维修工单编号？"),
]
NO_ANSWER = [
    "图书馆周末是否全天开放？",
    "读者证挂失需要缴纳多少费用？",
    "实验室可以借用的护目镜型号是什么？",
    "激光设备的最大加工功率是多少？",
    "接驳车周末是否运行？",
    "访客停车每天收费多少？",
    "摄像机电池可以续借几次？",
    "录音间支持哪些音频格式？",
    "饮水设备的品牌和型号是什么？",
    "维修工单的处理时限是多少小时？",
]


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_corpus(directory):
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*.md")):
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return digest.hexdigest()


def build():
    docs_dir = ROOT / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    for name, content in DOCS.items():
        (docs_dir / name).write_text(content, encoding="utf-8")

    cases = []
    dev_fact_indexes = set(range(12))
    for index, (path, quote, direct, paraphrase) in enumerate(FACTS):
        content = DOCS[path]
        start = content.find(quote)
        if start < 0 or content.find(quote, start + 1) >= 0:
            raise ValueError(f"Fact quote must occur exactly once: {quote}")
        span = {
            "path": path,
            "start": start,
            "end": start + len(quote) - 1,
            "quote": quote,
        }
        split = "dev" if index in dev_fact_indexes else "test"
        category = "long_document_tail" if index >= 16 else "fact"
        cases.extend([
            {"id": f"fact_{index + 1:02d}_direct", "split": split,
             "category": category, "question": direct, "relevant_spans": [span]},
            {"id": f"fact_{index + 1:02d}_paraphrase", "split": split,
             "category": "paraphrase", "question": paraphrase, "relevant_spans": [span]},
        ])

    pairs = [(0, 1), (4, 6), (8, 11), (16, 18)]
    multi_questions = [
        "借书证遗失和阅览室座位暂时离开分别有什么时限？",
        "实验预约提前多久，取消最迟提前多久？",
        "接驳车间隔多久，夜间停车证何时失效？",
        "滤芯多久换一次，失物最多保管多少天？",
    ]
    for index, ((first, second), question) in enumerate(zip(pairs, multi_questions), 1):
        spans = []
        for fact_index in (first, second):
            path, quote, *_ = FACTS[fact_index]
            start = DOCS[path].index(quote)
            spans.append({
                "path": path, "start": start,
                "end": start + len(quote) - 1, "quote": quote,
            })
        cases.append({
            "id": f"multi_{index:02d}", "split": "test",
            "category": "multi_span", "question": question,
            "relevant_spans": spans,
        })

    for index, question in enumerate(NO_ANSWER, 1):
        cases.append({
            "id": f"no_answer_{index:02d}",
            "split": "dev" if index <= 4 else "test",
            "category": "no_answer", "question": question,
            "relevant_spans": [],
        })

    if len(cases) != 54:
        raise AssertionError(f"Expected 54 cases, got {len(cases)}")
    dev = [case for case in cases if case["split"] == "dev"]
    test = [case for case in cases if case["split"] == "test"]
    write_json(ROOT / "cases_dev.json", dev)
    write_json(ROOT / "cases_test.json", test)
    manifest = {
        "dataset_id": "synthetic_personal_kb_retrieval_v1",
        "version": "1.0.0",
        "data_kind": "synthetic",
        "created_date": "2026-12-06",
        "purpose": "retrieval pipeline validation; not real-world generalization evidence",
        "annotation_unit": "path + inclusive original Python character offsets + exact quote",
        "counts": {
            "documents": len(DOCS),
            "cases_total": len(cases),
            "cases_dev": len(dev),
            "cases_test": len(test),
            "answerable_total": sum(bool(case["relevant_spans"]) for case in cases),
            "no_answer_total": sum(not case["relevant_spans"] for case in cases),
        },
        "sha256": {
            "corpus": sha256_corpus(docs_dir),
            "documents": {
                path.name: sha256(path)
                for path in sorted(docs_dir.glob("*.md"))
            },
            "cases_dev.json": sha256(ROOT / "cases_dev.json"),
            "cases_test.json": sha256(ROOT / "cases_test.json"),
        },
        "limitations": [
            "All documents and questions are synthetic and authored for this project.",
            "The held-out split is a query holdout on this fixed synthetic corpus, not evidence of real-personal-document generalization.",
            "Do not use test split results to select parameters; any tuning after inspecting test results must be disclosed.",
        ],
    }
    write_json(ROOT / "manifest.json", manifest)
    print(json.dumps(manifest["counts"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build()
