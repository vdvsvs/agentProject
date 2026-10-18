"""Regression cases for privacy and retrieval gaps found before delivery."""

import json

import numpy as np
import pytest

from demo_agent import KnowledgeTools
from knowledge_agent import build_model_payload, redact_sensitive_data
from vector_search import VectorKnowledgeTools


def test_common_accommodation_paraphrase(tmp_path):
    (tmp_path / "travel.md").write_text(
        "国内出差酒店住宿报销每人每晚上限480元。", encoding="utf-8"
    )
    found = KnowledgeTools(tmp_path).search("到外地办公住旅馆，一晚上最多能报多少钱？")
    assert found and found[0]["path"] == "travel.md"
    assert KnowledgeTools(tmp_path).search("月球基地氧气配额") == []


def test_email_and_named_secrets_are_redacted_locally_before_transport():
    text = 'Contact user@example.test; api_key="fictional-value"; token=sample-token'
    safe = redact_sensitive_data(text)
    for value in ("user@example.test", "fictional-value", "sample-token"):
        assert value not in safe
    payload = build_model_payload(text, [])
    assert payload["question"] == safe
    assert "user:pass@" not in redact_sensitive_data("https://user:pass@example.test/path")


def test_private_key_is_blocked_before_transport():
    with pytest.raises(ValueError, match="Private key") as error:
        build_model_payload("-----BEGIN PRIVATE KEY-----\nfictional\n", [])
    assert "fictional" not in str(error.value)


class TruncatingEncoder:
    """Expose tail loss when an embedding input exceeds its token budget."""

    def __init__(self):
        self.inputs = []

    def embed(self, texts):
        self.inputs.extend(texts)
        for text in texts:
            yield np.array([1., 0.] if "尾部恢复码" in text[:512] else [0., 1.])

    def query_embed(self, query):
        yield np.array([1., 0.])


def test_long_chunk_tail_recall_and_index_recovery(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    original = "背景说明。" * 170 + "尾部恢复码是ORCHID。"
    (root / "long.md").write_text(original, encoding="utf-8")
    encoder = TruncatingEncoder()
    instances = []
    try:
        tools = VectorKnowledgeTools(root, tmp_path / "index", encoder=encoder)
        instances.append(tools)
        found = tools.search("尾部恢复码")
        assert found and found[0]["path"] == "long.md"
        source = tools.read("long.md", found[0]["chunk_id"])
        assert "ORCHID" in source["content"]
        assert source["content"] == original[source["start"]:source["end"] + 1]
        assert all(len(text.encode("utf-8")) <= 480 for text in encoder.inputs)
        encoder.inputs.clear()
        reloaded = VectorKnowledgeTools(root, tmp_path / "index", encoder=encoder)
        instances.append(reloaded)
        assert not encoder.inputs
        (root / "long.md").write_text("尾部恢复码已更换为IRIS。", encoding="utf-8")
        updated = VectorKnowledgeTools(root, tmp_path / "index", encoder=encoder)
        instances.append(updated)
        assert updated.collection.count() == 1
        assert "ORCHID" not in json.dumps(updated.chunks)
        rebuilt = VectorKnowledgeTools(root, tmp_path / "rebuilt", encoder=encoder)
        instances.append(rebuilt)
        assert rebuilt.search("尾部恢复码") == updated.search("尾部恢复码")
    finally:
        for instance in instances:
            instance.client.close()
