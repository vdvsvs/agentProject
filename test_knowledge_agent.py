from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest

from knowledge_agent import (
    chunk_documents,
    build_answer_context,
    build_grounded_response,
    build_model_payload,
    redact_sensitive_data,
    get_model_api_key,
    load_model_config,
    read_markdown_directory,
    search_documents,
)


def main() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "project.md").write_text("Agent 项目评测", encoding="utf-8")
        documents = read_markdown_directory(root)
    assert documents, "Expected Markdown documents"

    chunks = chunk_documents(documents)
    assert chunks, "Expected document chunks"
    assert {"path", "chunk_id", "start", "end", "content"} <= chunks[0].keys()

    matches = search_documents(chunks, ["Agent"])
    assert matches, "Expected at least one Agent match"
    assert str(matches[0]["path"]) in build_answer_context("Agent", matches)
    assert "已确认" in build_grounded_response("Agent", matches[:1])
    assert "无法确认" in build_grounded_response("未知", [])
    payload = build_model_payload("Agent", matches[:1])
    assert payload["question"] == "Agent"
    assert str(matches[0]["path"]) in payload["evidence"]
    assert "instructions" in payload
    config = load_model_config()
    assert config["model"]
    assert config["base_url"]
    assert config["credential_name"]
    redacted = redact_sensitive_data("phone 13800138000 id 110101199001011234")
    assert "13800138000" not in redacted
    assert "110101199001011234" not in redacted
    with patch("keyring.get_password", return_value=None):
        try:
            get_model_api_key("missing-test-credential")
        except RuntimeError as error:
            assert "missing-test-credential" in str(error)
        else:
            raise AssertionError("Missing API key should raise RuntimeError")

    no_matches = search_documents(chunks, ["不存在的测试词"])
    assert no_matches == [], "Expected no matches for unknown keyword"

    print("All fixed tests passed")


def test_knowledge_agent_checks():
    main()


def test_invalid_markdown_stops_loading_without_exposing_path(tmp_path):
    (tmp_path / "private-note.md").write_bytes(b"\xff")

    with pytest.raises(ValueError, match="UTF-8") as error:
        read_markdown_directory(tmp_path)

    assert "private-note.md" not in str(error.value)


if __name__ == "__main__":
    main()


def test_chunking_supports_sentence_boundaries_overlap_and_source_offsets():
    from knowledge_agent import chunk_documents

    sentence = "甲" * 18 + "。"
    content = sentence * 3
    chunks = chunk_documents(
        [{"path": "notes.md", "content": content}],
        chunk_size=30,
        chunk_overlap=4,
    )

    assert len(chunks) >= 2
    for chunk in chunks:
        assert len(chunk["content"]) <= 30
        assert content[chunk["start"]:chunk["end"] + 1] == chunk["content"]

    for previous, current in zip(chunks, chunks[1:]):
        overlap_start = current["start"]
        overlap_end = previous["end"] + 1
        assert overlap_end - overlap_start == 4
        assert previous["content"][-4:] == current["content"][:4]


def test_chunking_rejects_invalid_parameters():
    from knowledge_agent import chunk_documents

    documents = [{"path": "notes.md", "content": "一段内容。"}]
    with pytest.raises(ValueError, match="positive integer"):
        chunk_documents(documents, chunk_size=0)
    with pytest.raises(ValueError, match="smaller than"):
        chunk_documents(documents, chunk_size=10, chunk_overlap=10)
    with pytest.raises(ValueError, match="non-negative"):
        chunk_documents(documents, chunk_size=10, chunk_overlap=-1)



def test_default_chunking_preserves_fixed_width_baseline():
    content = "甲" * 1001 + "\n\n" + "乙" * 1001
    chunks = chunk_documents([{"path": "baseline.md", "content": content}])

    assert [(item["start"], item["end"]) for item in chunks] == [
        (0, 999), (1000, 1000), (1003, 2002), (2003, 2003)
    ]
    for item in chunks:
        assert content[item["start"]:item["end"] + 1] == item["content"]
