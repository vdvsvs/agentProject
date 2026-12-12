from __future__ import annotations

import copy
import hashlib
import os
import tempfile
import zipfile

from lxml import etree as ET


SOURCE = r"C:\Users\王荣添\Desktop\1.任务书.docx"
OUTPUT = r"C:\Users\王荣添\Desktop\1.任务书-王荣添-填写稿.docx"
SOURCE_SHA256 = "1FC13EDBC2BB349A4FD31388A19C3087924F247F93BC6A8E7029DA8DECDEE4B0"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
NS = {"w": W}

PURPOSE = (
    "本课题围绕个人学习资料和项目文档的查找与利用，设计并实现基于混合检索的个人知识库问答系统。"
    "系统读取指定目录中的 Markdown 文档，结合关键词与向量检索查找相关原文，在回答中展示可回查的来源；"
    "资料不足时提示用户，涉及远端模型时保留明确授权。课题重点检验不同检索方式对证据召回与排序的影响，"
    "并检查回答引用是否能支持相关结论。"
)

TASKS = [
    "（1）梳理个人知识库问答的使用流程和约束，明确文档读取、片段切分、问题检索、回答引用及无答案提示等需求。",
    "（2）分析并说明系统架构与主要模块，整理文档处理、关键词检索、向量检索、混合排序、网页交互及模型调用的流程。",
    "（3）核对并完善系统功能，检查本地文档范围、来源追踪、引用校验、敏感信息处理和远端模型授权等边界。",
    "（4）设计固定检索测试集，覆盖同义问法、多片段证据和资料不足问题；比较关键词、向量及混合检索的 Recall@K、MRR、无答案误命中和查询耗时。",
    "（5）另设未参与调参的验收题，并人工核对代表性回答的事实与引用；记录失败案例，说明测试资料、评测口径和适用范围。",
]

REQUIREMENTS = [
    "围绕检索增强生成、个人知识管理、中文信息检索、向量检索、混合检索和回答依据核验等主题查阅近年论文及技术资料。整理研究现状和关键概念，区分论文结论、项目实现与个人分析，按学校格式标注引用。",
    "采用文献研究、需求分析、系统设计与实现、对照实验及功能测试等方法。检索对照使用相同语料、问题、候选数量和运行环境；记录题目集版本、评价指标与结果，不用参与调参的样例冒充独立验收结果。",
    "参考文献应覆盖信息检索、检索增强生成、语义向量、混合排序、问答依据核验及系统工程等方向，优先采用可核验的学术论文和官方技术文档。正文引用与文末条目一一对应，并遵守学校规定的格式。",
    "在现有代码基础上说明文档读取与切分、关键词和向量候选生成、融合排序、网页问答及来源核验流程。测试相关证据召回、排序、无答案误命中和查询耗时；对照指标包括 Recall@K、MRR 等。另用独立题目检查引用依据和系统主要交互，不预先承诺未经验证的准确率或性能指标。",
    "仅处理授权的文档和测试资料，维持指定目录访问限制。需要向远端模型发送问题或文档片段时，按系统现有流程取得明确许可；对自动评测结果进行抽样人工复核，记录测试集局限，不将虚构样例上的结果表述为真实用户效果。",
]

DATES = [
    "2026年11月17日-2026年11月23日",
    "2026年11月24日-2026年12月20日",
    "2026年12月21日-2027年01月10日",
    "2027年01月11日-2027年02月07日",
    "2027年02月08日-2027年02月28日",
    "2027年03月01日-2027年03月21日",
    "2027年03月22日-2027年04月11日",
    "2027年04月12日-2027年04月25日",
    "2027年04月26日-2027年05月16日",
]

SCHEDULE = [
    ["1. 核对课题范围、系统现状和任务要求，整理项目模块与现有测试。", "2. 明确论文问题、验收范围和需要补充的独立测试。"],
    ["1. 查阅检索增强生成、混合检索和回答依据核验相关资料。", "2. 完成开题材料或按学院安排参加开题环节。"],
    ["1. 梳理用户流程、功能需求、只读边界和远端模型授权要求。", "2. 固定语料、问题集版本及评测口径，准备未参与调参的验收题。"],
    ["1. 整理系统架构、文档处理、检索融合和问答来源校验设计。", "2. 复核现有实现与设计说明的一致性，确定必要的改进项。"],
    ["1. 完成系统流程图、模块图及核心页面和接口说明。", "2. 整理实验步骤、测试环境和数据记录方式。"],
    ["1. 完成必要的功能补充和离线回归检查。", "2. 对关键词、向量和混合检索进行同条件对照，保存原始评测报告。"],
    ["1. 分析召回、排序、无答案误命中及耗时结果。", "2. 使用独立验收题并人工抽查回答事实与引用依据，记录失败案例。"],
    ["1. 撰写论文初稿，说明需求、设计、实现、实验与局限。", "2. 根据指导意见修改论文并准备预答辩材料。"],
    ["1. 按学校要求修改论文、核对引用格式并完成定稿。", "2. 整理代码、运行说明、演示材料并参加毕业答辩。"],
]


def paragraph_text(paragraph: ET._Element) -> str:
    return "".join(node.text or "" for node in paragraph.findall(".//w:t", NS))


def cell_text(cell: ET._Element) -> str:
    return "".join(paragraph_text(node) for node in cell.findall("./w:p", NS))


def set_paragraph_text(paragraph: ET._Element, value: str) -> None:
    texts = paragraph.findall(".//w:t", NS)
    if texts:
        texts[0].text = value
        for node in texts[1:]:
            node.text = ""
            node.attrib.pop("{http://www.w3.org/XML/1998/namespace}space", None)
        return

    run = ET.SubElement(paragraph, f"{{{W}}}r")
    ppr = paragraph.find("w:pPr", NS)
    if ppr is not None:
        run_props = ppr.find("w:rPr", NS)
        if run_props is not None:
            run.append(copy.deepcopy(run_props))
    text = ET.SubElement(run, f"{{{W}}}t")
    text.text = value


def new_body_paragraph(template: ET._Element, value: str) -> ET._Element:
    paragraph = copy.deepcopy(template)
    paragraph.attrib.pop(f"{{{W14}}}paraId", None)
    paragraph.attrib.pop(f"{{{W14}}}textId", None)
    set_paragraph_text(paragraph, value)
    return paragraph


def insert_after(parent: ET._Element, anchor: ET._Element, addition: ET._Element) -> None:
    parent.insert(parent.index(anchor) + 1, addition)


def set_on_off(parent: ET._Element, name: str, value: bool) -> None:
    node = parent.find(f"w:{name}", NS)
    if node is None:
        node = ET.SubElement(parent, f"{{{W}}}{name}")
    node.set(f"{{{W}}}val", "1" if value else "0")


def main() -> None:
    with open(SOURCE, "rb") as handle:
        if hashlib.sha256(handle.read()).hexdigest().upper() != SOURCE_SHA256:
            raise ValueError("The source task book changed; inspect it before filling")
    if os.path.abspath(SOURCE) == os.path.abspath(OUTPUT):
        raise ValueError("Output must not overwrite the original task book")

    with zipfile.ZipFile(SOURCE, "r") as source_zip:
        infos = {entry.filename: copy.copy(entry) for entry in source_zip.infolist()}
        parts = {entry.filename: source_zip.read(entry.filename) for entry in source_zip.infolist()}

    root = ET.fromstring(parts["word/document.xml"])
    cells = root.findall(".//w:body/w:tbl/w:tr/w:tc", NS)
    identity = "".join(cell_text(cell) for cell in cells)
    expected = ["王荣添", "2023140034731", "软件工程", "基于混合检索的个人知识库问答系统设计与实现"]
    if not all(value in identity for value in expected):
        raise ValueError("Student/topic metadata differs from the reviewed task book")

    purpose_cell = next(cell for cell in cells if cell_text(cell).startswith("研究（设计）目的与任务："))
    purpose_paragraphs = purpose_cell.findall("./w:p", NS)
    if len(purpose_paragraphs) != 4:
        raise ValueError("Unexpected purpose/task paragraph structure")
    empty_task_template = purpose_paragraphs[3]
    insert_after(purpose_cell, purpose_paragraphs[1], new_body_paragraph(empty_task_template, PURPOSE))
    task_heading = next(p for p in purpose_cell.findall("./w:p", NS) if paragraph_text(p) == "二、主要任务")
    anchor = task_heading
    for task in TASKS:
        addition = new_body_paragraph(empty_task_template, task)
        insert_after(purpose_cell, anchor, addition)
        anchor = addition
    trailing_empty = purpose_cell.findall("./w:p", NS)[-1]
    if not paragraph_text(trailing_empty):
        purpose_cell.remove(trailing_empty)

    requirements_cell = next(cell for cell in cells if cell_text(cell).startswith("基本要求："))
    requirement_paragraphs = requirements_cell.findall("./w:p", NS)
    if len(requirement_paragraphs) != 7:
        raise ValueError("Unexpected basic-requirements paragraph structure")
    body_template = requirement_paragraphs[-1]
    headings = requirement_paragraphs[1:6]
    expected_headings = ["调查研究要求", "研究方法", "参考文献要求", "设计技术要求", "注意事项"]
    if [paragraph_text(p) for p in headings] != expected_headings:
        raise ValueError("Basic-requirements headings changed")
    for heading, text in zip(headings, REQUIREMENTS, strict=True):
        insert_after(requirements_cell, heading, new_body_paragraph(body_template, text))
        ppr = heading.find("w:pPr", NS)
        if ppr is None:
            ppr = ET.Element(f"{{{W}}}pPr")
            heading.insert(0, ppr)
        set_on_off(ppr, "keepNext", True)
    blank_tail = requirements_cell.findall("./w:p", NS)[-1]
    if not paragraph_text(blank_tail):
        requirements_cell.remove(blank_tail)

    table = root.find(".//w:body/w:tbl", NS)
    rows = table.findall("./w:tr", NS)
    timeline_rows = rows[5:14]
    if len(timeline_rows) != 9:
        raise ValueError("Expected nine timeline rows")
    header_props = rows[4].find("w:trPr", NS)
    if header_props is None:
        header_props = ET.Element(f"{{{W}}}trPr")
        rows[4].insert(0, header_props)
    set_on_off(header_props, "tblHeader", True)
    for row, date, tasks in zip(timeline_rows, DATES, SCHEDULE, strict=True):
        row_props = row.find("w:trPr", NS)
        if row_props is None:
            row_props = ET.Element(f"{{{W}}}trPr")
            row.insert(0, row_props)
        set_on_off(row_props, "cantSplit", True)
        row_cells = row.findall("./w:tc", NS)
        date_cell, task_cell = row_cells[2], row_cells[3]
        date_paragraphs = date_cell.findall("./w:p", NS)
        old_date_text = cell_text(date_cell)
        if not date_paragraphs or not any(year in old_date_text for year in ("2025", "2026")):
            raise ValueError(
                f"Unexpected timeline date structure: paragraphs={len(date_paragraphs)}, text={old_date_text!r}"
            )
        set_paragraph_text(date_paragraphs[0], date)
        task_paragraphs = task_cell.findall("./w:p", NS)
        if len(task_paragraphs) < len(tasks):
            raise ValueError("Timeline task row lacks editable task paragraphs")
        for paragraph, text in zip(task_paragraphs, tasks, strict=False):
            set_paragraph_text(paragraph, text)
        for paragraph in task_paragraphs[len(tasks):]:
            task_cell.remove(paragraph)

    updated_parts = dict(parts)
    updated_parts["word/document.xml"] = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
    directory = os.path.dirname(OUTPUT)
    fd, temporary = tempfile.mkstemp(suffix=".docx", dir=directory)
    os.close(fd)
    try:
        with zipfile.ZipFile(temporary, "w") as output_zip:
            for name, data in updated_parts.items():
                output_zip.writestr(infos[name], data)
        os.replace(temporary, OUTPUT)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)

    with zipfile.ZipFile(OUTPUT, "r") as result_zip:
        final_parts = {entry.filename: result_zip.read(entry.filename) for entry in result_zip.infolist()}
        if result_zip.testzip() is not None:
            raise ValueError("Output DOCX ZIP validation failed")
    changed = [name for name in parts if parts[name] != final_parts[name]]
    if set(parts) != set(final_parts) or changed != ["word/document.xml"]:
        raise ValueError(f"Unexpected package changes: {changed}")
    print(f"Created {OUTPUT}")
    print(f"Changed package parts: {', '.join(changed)}")


if __name__ == "__main__":
    main()
