"""Real Chroma persistence tests with deterministic embeddings and no network."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from vector_search import VectorKnowledgeTools


class FakeEncoder:
    def __init__(self):
        self.embedded = []

    def embed(self, texts):
        self.embedded.extend(texts)
        for text in texts:
            yield np.array([1., 0., 0.] if "口令" in text or "password" in text else [0., 1., 0.])

    def query_embed(self, query):
        yield np.array([0., 0., 1.] if query == "火星" else [1., 0., 0.])


def main():
    with TemporaryDirectory() as directory:
        root = Path(directory) / "docs"
        root.mkdir()
        (root / "accounts.md").write_text("口令遗忘后通过企业邮箱恢复。", encoding="utf-8")
        (root / "leave.md").write_text("请假需要主管批准。", encoding="utf-8")
        index = Path(directory) / "index"
        encoder = FakeEncoder()
        with patch("socket.socket.connect", side_effect=AssertionError("Network is forbidden")):
            tools = VectorKnowledgeTools(root, index, encoder=encoder)
            assert len(encoder.embedded) == 2
            found = tools.search("凭据丢失")
            assert len(found) == 1 and found[0]["path"] == "accounts.md"
            assert tools.read(found[0]["path"], found[0]["chunk_id"])["start"] == 0
            assert tools.search("火星") == [] and tools.search("") == []
            assert tools.search("凭据", limit=0) == []
            assert "error" in tools.read("../private.md", 1)
            encoder.embedded.clear()
            reloaded = VectorKnowledgeTools(root, index, encoder=encoder, mode="hybrid")
            assert not encoder.embedded
            assert reloaded.search("凭据丢失")[0]["path"] == "accounts.md"
            (root / "accounts.md").write_text("口令恢复现在需要人工验证。", encoding="utf-8")
            refreshed = VectorKnowledgeTools(root, index, encoder=encoder)
            assert len(encoder.embedded) == 1 and refreshed.collection.count() == 2
            assert "人工验证" in refreshed.read("accounts.md", 1)["content"]
            other = Path(directory) / "other"
            other.mkdir()
            empty = VectorKnowledgeTools(other, index, encoder=encoder)
            assert empty.search("凭据") == [] and empty.collection.count() == 0
            assert refreshed.collection.count() == 2
            for instance in (tools, reloaded, refreshed, empty):
                instance.client.close()
        try:
            VectorKnowledgeTools(root, root / "index", encoder=encoder)
        except ValueError:
            pass
        else:
            raise AssertionError("Index must not be written inside the read-only docs root")
        try:
            VectorKnowledgeTools(root, index, encoder=encoder, embedding_cache=root / "models")
        except ValueError:
            pass
        else:
            raise AssertionError("Embedding cache must not be written inside the read-only docs root")
    print("Vector persistence, hybrid ranking and offline boundary tests passed")


def test_vector_search_checks():
    main()


if __name__ == "__main__":
    main()
