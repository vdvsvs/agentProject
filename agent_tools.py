"""Tool argument validation and per-request evidence tracking."""

import json
import re

from knowledge_agent import redact_sensitive_data, validate_model_path


CITATION = re.compile(
    r"\[([^\[\]\n]+?)\s*\|\s*chunk\s+([1-9]\d*)"
    r"(?:\s*[,，|]\s*(?:chars?|字符)\s*\d+\s*[-–—]\s*\d+)?\s*\]"
)


def cited_sources(answer):
    return {(path.strip(), int(number)) for path, number in CITATION.findall(answer)}


def unverified_citations(answer, read_sources):
    return cited_sources(answer) - read_sources.keys()


def answer_body(answer):
    return answer.split("\n\n已读取来源：", 1)[0].strip()


def has_malformed_citation(answer):
    remainder = CITATION.sub("", answer)
    return re.search(r"\[[^\[\]\n]*(?:\|\s*chunk\b|\.md\s*\|)", remainder, re.IGNORECASE) is not None


def finish_answer(answer, read_sources):
    if not read_sources:
        return "依据不足：没有读取到可引用的文档片段。"
    answer = answer_body(answer)
    if not cited_sources(answer) or unverified_citations(answer, read_sources) or has_malformed_citation(answer):
        answer = "依据不足：模型回答的引用未通过核对，请重新提问或查看来源原文。"
    sources = "\n".join(f"- {path} | chunk {number}" for path, number in sorted(read_sources))
    return f"{answer}\n\n已读取来源：\n{sources}"


def redact_model_result(value):
    """Redact document text fields before a tool result reaches the model."""
    if isinstance(value, dict):
        if "path" in value:
            validate_model_path(value["path"])
        return {
            key: redact_sensitive_data(item)
            if key in {"content", "preview"} and isinstance(item, str)
            else redact_model_result(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_model_result(item) for item in value]
    return value


def decode_tool_call(call):
    args = json.loads(call.arguments)
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be an object")
    if (
        call.name == "search"
        and set(args) == {"query"}
        and isinstance(args["query"], str)
        and args["query"].strip()
    ) or (
        call.name == "read"
        and set(args) == {"path", "chunk_id"}
        and isinstance(args["path"], str)
        and type(args["chunk_id"]) is int
        and args["chunk_id"] > 0
    ):
        return call.name, args
    raise ValueError("Invalid tool name or arguments")


def execute_tool_call(call, tools):
    try:
        name, args = decode_tool_call(call)
    except (ValueError, TypeError):
        return {"error": "Invalid tool name or arguments"}
    return getattr(tools, name)(**args)


class EvidenceTools:
    """Allow reads only after search within this request or stdio session."""

    def __init__(self, tools):
        self.tools = tools
        self.searchable = set()
        self.read_sources = {}

    def reset(self):
        self.searchable.clear()
        self.read_sources.clear()

    def search(self, query):
        results = self.tools.search(query)
        self.searchable.update((item["path"], item["chunk_id"]) for item in results)
        return results

    def read(self, path, chunk_id):
        if (path, chunk_id) not in self.searchable:
            return {"error": "Search for this excerpt before reading it"}
        source = self.tools.read(path, chunk_id)
        if "error" not in source:
            self.read_sources[(path, chunk_id)] = source
        return source
