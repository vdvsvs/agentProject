"""Configurable source-preserving Markdown chunking."""

import re


CHUNK_SIZE = 1000
CHUNK_OVERLAP = 0


def chunk_documents(
    documents: list[dict[str, str | int]],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[dict[str, str | int]]:
    """Split paragraphs and preserve original inclusive character offsets.

    The default 1000/0 configuration preserves the original fixed-width
    baseline. Other settings prefer sentence endings in the final 40% of
    each chunk, then apply the requested overlap.
    """
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")
    if isinstance(chunk_overlap, bool) or not isinstance(chunk_overlap, int):
        raise ValueError("chunk_overlap must be a non-negative integer")
    if chunk_overlap < 0:
        raise ValueError("chunk_overlap must be a non-negative integer")
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks = []
    boundary_pattern = re.compile(r"[。！？!?；;.]")
    for document in documents:
        content = str(document["content"])
        chunk_id, search_start = 1, 0
        for paragraph in content.split("\n\n"):
            paragraph_start = content.find(paragraph, search_start)
            if not paragraph:
                search_start += 2
                continue
            offset = 0
            while offset < len(paragraph):
                hard_end = min(offset + chunk_size, len(paragraph))
                end = hard_end
                if hard_end < len(paragraph) and not (
                    chunk_size == CHUNK_SIZE and chunk_overlap == CHUNK_OVERLAP
                ):
                    minimum_boundary = offset + max(
                        chunk_overlap + 1, (chunk_size * 3) // 5
                    )
                    matches = list(
                        boundary_pattern.finditer(
                            paragraph, minimum_boundary, hard_end
                        )
                    ) if minimum_boundary < hard_end else []
                    if matches:
                        end = matches[-1].end()
                text = paragraph[offset:end]
                chunks.append({
                    "path": document["path"],
                    "chunk_id": chunk_id,
                    "start": paragraph_start + offset,
                    "end": paragraph_start + end - 1,
                    "content": text,
                })
                chunk_id += 1
                if end >= len(paragraph):
                    break
                offset = max(offset + 1, end - chunk_overlap)
            search_start = paragraph_start + len(paragraph) + 2
    return chunks
