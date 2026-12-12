from __future__ import annotations

import copy
import hashlib
import os
import tempfile
import zipfile

from lxml import etree as ET


SOURCE = r"C:\Users\王荣添\Desktop\课题申报表-2023140034731-王荣添.docx"
OUTPUT = r"C:\Users\王荣添\Desktop\课题申报表-毕设填充版-王荣添.docx"
SOURCE_SHA256 = "4602AE8CE3BFB50DD5D7FD33872833E4674D742261A8DFB30275CAAA90FB4A58"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def text_of(node: ET.Element) -> str:
    return "".join(part.text or "" for part in node.findall(".//w:t", NS))


def set_text(paragraph: ET.Element, value: str) -> None:
    texts = paragraph.findall(".//w:t", NS)
    if not texts:
        raise ValueError("Target paragraph has no text run")
    texts[0].text = value
    for node in texts[1:]:
        node.text = ""
        node.attrib.pop("{http://www.w3.org/XML/1998/namespace}space", None)


def main() -> None:
    with open(SOURCE, "rb") as source_file:
        source_hash = hashlib.sha256(source_file.read()).hexdigest().upper()
    if source_hash != SOURCE_SHA256:
        raise ValueError("Template hash changed; inspect and distill the new source before editing")
    if os.path.abspath(SOURCE) == os.path.abspath(OUTPUT):
        raise ValueError("Output must not overwrite the retained template")

    narrative = [
        "选题背景",
        "随着个人学习资料、项目文档和数字笔记不断增加，用户常需在多个文件中查找信息。传统关键词搜索不易处理自然语言提问和同义表达。本课题依托现有知识库问答项目，设计并实现本地文档检索与问答系统，重点研究混合检索、回答来源核对和文档访问边界，形成可运行、可测试的工程实践成果。",
        "主要内容",
        "明确个人知识库的使用需求，梳理文档导入、问题检索、答案生成和来源回查流程，确定系统模块及整体架构。",
        "实现 Markdown 文档读取、切分和片段定位，构建关键词检索、向量检索与混合检索流程，为用户问题召回相关原文。",
        "实现网页端文档浏览和问题查询，根据检索到的资料组织回答，并展示引用文档及原文片段；资料不足时明确提示。",
        "设置文档目录访问范围，对可能包含个人信息的内容进行处理；调用远端模型前要求用户明确授权，控制资料发送范围。",
        "建立固定测试问题集，检查相关片段召回、同义问法、无答案识别和主要交互流程，对比不同检索方式的结果与耗时，分析测试范围和局限。",
        "预期成果",
        "完成可本地运行的个人知识库问答系统，支持文档检索、网页提问、回答来源查看及资料不足提示。",
        "完成关键词、向量和混合检索功能及相应对照评测，整理系统设计、测试案例和评测结果，分析系统适用范围。",
        "提交完整项目源代码、运行配置和使用说明，并完成系统功能测试与演示材料。",
        "完成毕业设计论文和答辩演示文稿，说明系统设计、主要实现及测试结果。",
        "表现形式",
        "提交系统源代码及运行说明，包含网页、服务端、检索模块、评测脚本和离线测试材料。",
        "录制 5-8 分钟系统演示视频，展示文档浏览、问题查询、混合检索、来源回查和资料不足提示。",
        "按学校格式提交毕业设计论文，说明选题背景、需求分析、系统设计、功能实现和测试结果。",
        "制作答辩演示 PPT，介绍课题背景、系统架构、核心功能、检索评测和项目总结。",
    ]

    with zipfile.ZipFile(SOURCE, "r") as source_zip:
        source_infos = {item.filename: copy.copy(item) for item in source_zip.infolist()}
        original_parts = {item.filename: source_zip.read(item.filename) for item in source_zip.infolist()}

    document_xml = original_parts["word/document.xml"]
    root = ET.fromstring(document_xml)
    cells = root.findall(".//w:body/w:tbl/w:tr/w:tc", NS)

    topic_cell = next(cell for cell in cells if "基于Flask的" in text_of(cell))
    set_text(topic_cell.find("w:p", NS), "基于混合检索的个人知识库问答系统设计与实现")
    for run in topic_cell.findall(".//w:r", NS):
        rpr = run.find("w:rPr", NS)
        if rpr is not None:
            highlight = rpr.find("w:highlight", NS)
            if highlight is not None:
                rpr.remove(highlight)

    source_cell = next(cell for cell in cells if text_of(cell).startswith("科研项目"))
    source_symbols = source_cell.findall(".//w:sym", NS)
    if len(source_symbols) != 4:
        raise ValueError(f"Expected four source checkboxes, found {len(source_symbols)}")
    source_symbols[1].set(f"{{{W}}}char", "00FE")
    source_symbols[3].set(f"{{{W}}}char", "00A8")

    narrative_cell = next(cell for cell in cells if text_of(cell).startswith("课题简介"))
    paragraphs = narrative_cell.findall("w:p", NS)
    if len(paragraphs) != 22 or not text_of(paragraphs[0]).startswith("课题简介"):
        raise ValueError(f"Unexpected narrative structure: {len(paragraphs)} paragraphs")
    if [text_of(paragraphs[i]) for i in (1, 3, 9, 14)] != ["选题背景", "主要内容", "预期成果", "表现形式"]:
        raise ValueError("Narrative section headings changed; map the new template before editing")
    for index, value in enumerate(narrative, start=1):
        set_text(paragraphs[index], value)

    updated_parts = dict(original_parts)
    updated_parts["word/document.xml"] = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
    fd, temp_path = tempfile.mkstemp(suffix=".docx", dir=os.path.dirname(OUTPUT))
    os.close(fd)
    try:
        with zipfile.ZipFile(temp_path, "w") as output_zip:
            for name, data in updated_parts.items():
                output_zip.writestr(source_infos[name], data)
        os.replace(temp_path, OUTPUT)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    with zipfile.ZipFile(OUTPUT, "r") as result_zip:
        result_parts = {item.filename: result_zip.read(item.filename) for item in result_zip.infolist()}
    if original_parts.keys() != result_parts.keys():
        raise ValueError("Package part inventory changed")
    changed = [name for name in original_parts if original_parts[name] != result_parts[name]]
    if changed != ["word/document.xml"]:
        raise ValueError(f"Unexpected package changes: {changed}")
    print(f"Created {OUTPUT}")
    print(f"Changed package parts: {', '.join(changed)}")


if __name__ == "__main__":
    main()
