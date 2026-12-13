"""Okapi BM25 retrieval baseline over the same source chunks as other modes."""

import re
from collections import Counter
from math import log
from pathlib import Path
from time import perf_counter

from demo_agent import KnowledgeTools, _record_retrieval_stage
from knowledge_agent import CHUNK_OVERLAP, CHUNK_SIZE

MIN_BM25_SCORE = 8.0
CALIBRATION_CHUNK_COUNT = 11


def tokenize(text):
    """Tokenize Chinese with overlapping bigrams and preserve term frequency."""
    for variants, canonical in (
        (("旅馆", "宾馆"), "酒店 住宿"),
        (("外地办公",), "出差"),
        (("能报多少钱", "能报多少", "报多少钱"), "报销"),
        (("口令",), "密码"),
        (("想不起来",), "忘记 重置"),
    ):
        if any(term in text for term in variants):
            text += " " + canonical
    tokens = []
    for token in re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]+", text.lower()):
        if re.fullmatch(r"[\u4e00-\u9fff]+", token):
            if len(token) > 1:
                tokens.extend(token[index:index + 2] for index in range(len(token) - 1))
        elif len(token) > 1:
            tokens.append(token)
    return tokens


class BM25KnowledgeTools(KnowledgeTools):
    """A standalone BM25 retriever; it does not alter the existing hybrid mode."""

    def __init__(
        self,
        root: Path,
        *,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        k1: float = 1.5,
        b: float = 0.75,
    ):
        if k1 <= 0:
            raise ValueError("k1 must be positive")
        if not 0 <= b <= 1:
            raise ValueError("b must be between 0 and 1")
        super().__init__(root, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.k1 = float(k1)
        self.b = float(b)
        self.term_frequencies = []
        self.document_frequencies = Counter()
        for chunk in self.chunks:
            frequencies = Counter(tokenize(str(chunk["content"])))
            self.term_frequencies.append(frequencies)
            self.document_frequencies.update(frequencies.keys())
        self.document_count = len(self.chunks)
        self.average_length = (
            sum(sum(row.values()) for row in self.term_frequencies)
            / self.document_count
            if self.document_count else 0.0
        )
        self.inverse_document_frequency = {
            term: log(
                1 + (self.document_count - frequency + 0.5)
                / (frequency + 0.5)
            )
            for term, frequency in self.document_frequencies.items()
        }

    def _search(self, query: str, limit: int = 5, *, trace=None) -> list[dict]:
        started = perf_counter()
        if not query.strip() or limit <= 0 or not self.chunks:
            _record_retrieval_stage(trace, "bm25", started, [])
            return []
        query_terms = set(tokenize(query))
        if not query_terms:
            _record_retrieval_stage(trace, "bm25", started, [])
            return []

        # Scale the calibrated floor by the maximum possible IDF (df=1), so
        # a small corpus is not penalized merely for its lower BM25 score scale.
        minimum_score = MIN_BM25_SCORE * (
            log(1 + (self.document_count - 0.5) / 1.5)
            / log(1 + (CALIBRATION_CHUNK_COUNT - 0.5) / 1.5)
        )
        ranked = []
        for index, frequencies in enumerate(self.term_frequencies):
            length = sum(frequencies.values())
            normalization = (
                self.k1 * (1 - self.b + self.b * length / self.average_length)
                if self.average_length else self.k1
            )
            score = 0.0
            for term in query_terms:
                term_frequency = frequencies.get(term, 0)
                if not term_frequency:
                    continue
                inverse = self.inverse_document_frequency.get(term, 0.0)
                score += (
                    inverse * term_frequency * (self.k1 + 1)
                    / (term_frequency + normalization)
                )
            if score < minimum_score:
                continue
            chunk = self.chunks[index]
            ranked.append({
                "path": chunk["path"],
                "chunk_id": chunk["chunk_id"],
                "score": round(score, 6),
                "preview": str(chunk["content"])[:120],
            })

        ranked.sort(
            key=lambda item: (
                -item["score"], str(item["path"]), int(item["chunk_id"])
            )
        )
        results = ranked[:limit]
        _record_retrieval_stage(
            trace, "bm25", started, results, k1=self.k1, b=self.b,
        )
        return results
