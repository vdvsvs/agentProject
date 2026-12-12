"""Local Chinese embeddings, persistent Chroma index and reciprocal rank fusion."""

import argparse
import hashlib
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen


from demo_agent import KnowledgeTools, _record_retrieval_stage
=======
from demo_agent import KnowledgeTools
from knowledge_agent import CHUNK_OVERLAP, CHUNK_SIZE
from bm25_search import BM25KnowledgeTools
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
CACHE_DIR = Path(__file__).with_name(".knowledge_cache")
MODEL_REVISION = "677b527935023b31f309ecb027745526aa5f680f"
MODEL_FILES = {
    "config.json": "9088751d39abbf86ec3d19ffca92ad62ad19075f7e59712e6c71217fa125d1d3",
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
    "tokenizer_config.json": "e6f3b96db926a37d4039995fbf5ad17de158dfb8f6343d607e4dbaad18d75f5a",
    "special_tokens_map.json": "b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3",
    "vocab.txt": "45bbac6b341c319adc98a532532882e91a9cefc0329aa57bac9ae761c27b291c",
    "model_optimized.onnx": "1294ea4b6331115a353d81f96b85e8c8d7fdcc284453d5b2fab5b016230aad38",
}


def embedding_windows(path, content):
    """Bound UTF-8 bytes conservatively below BGE's 512-token limit.

    BGE's WordPiece tokenizer emits at most one token per input byte. Keep
    32 bytes for special tokens; overlap characters so facts can cross windows.
    Source chunk IDs and character offsets stay unchanged.
    """
    prefix = f"{Path(path).name[:24]}\n"
    budget = 480 - len(prefix.encode("utf-8"))
    start = 0
    while start < len(content):
        end, size = start, 0
        while end < len(content):
            width = len(content[end].encode("utf-8"))
            if size + width > budget:
                break
            size += width
            end += 1
        yield prefix + content[start:end]
        if end == len(content):
            break
        start = max(start + 1, end - 20)


def load_encoder(cache_dir: Path, *, download=False):
    from fastembed import TextEmbedding

    return TextEmbedding(
        model_name=MODEL_NAME,
        cache_dir=str(cache_dir),
        local_files_only=not download,
        specific_model_path=str(cache_dir) if (cache_dir / "model_optimized.onnx").is_file() else None,
        threads=2,
    )


def download_modelscope(cache_dir):
    cache_dir.mkdir(parents=True, exist_ok=True)
    base = f"https://modelscope.cn/models/qdrant/bge-small-zh-v1.5/resolve/{MODEL_REVISION}"
    for name, expected_hash in MODEL_FILES.items():
        path = cache_dir / name
        if path.exists():
            with path.open("rb") as cached:
                if hashlib.file_digest(cached, "sha256").hexdigest() == expected_hash:
                    continue
        temporary = path.with_suffix(path.suffix + ".part")
        digest = hashlib.sha256()
        with urlopen(f"{base}/{name}", timeout=30) as response, temporary.open("wb") as output:
            while block := response.read(1024 * 1024):
                output.write(block)
                digest.update(block)
        if digest.hexdigest() != expected_hash:
            raise ValueError(f"Embedding model checksum mismatch: {name}")
        temporary.replace(path)
        print(f"Downloaded and verified: {name}")


class VectorKnowledgeTools(KnowledgeTools):
    def __init__(
        self, root: Path, index_dir: Path = CACHE_DIR / "index", *,
        mode="vector", min_similarity=0.48, encoder=None,
        embedding_cache: Path = CACHE_DIR / "models",
        chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP,
    ):
        super().__init__(root, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        if mode not in ("vector", "hybrid"):
            raise ValueError("Expected vector or hybrid retrieval")
        if not 0 <= min_similarity <= 1:
            raise ValueError("Minimum similarity must be between 0 and 1")
        if index_dir.resolve().is_relative_to(root.resolve()):
            raise ValueError("Store the vector index outside the document directory")
        if embedding_cache.resolve().is_relative_to(root.resolve()):
            raise ValueError("Store the embedding cache outside the document directory")
        import chromadb
        from chromadb.config import Settings

        self.mode = mode
        self.min_similarity = min_similarity
        self.encoder = encoder if encoder is not None else load_encoder(embedding_cache)
        self.client = chromadb.PersistentClient(
            path=str(index_dir), settings=Settings(anonymized_telemetry=False)
        )
        namespace_identity = f"{root.resolve()}\0{MODEL_NAME}"
        if chunk_size != CHUNK_SIZE or chunk_overlap != CHUNK_OVERLAP:
            namespace_identity += f"\0chunking-v2\0{chunk_size}\0{chunk_overlap}"
        namespace = hashlib.sha256(namespace_identity.encode()).hexdigest()
        self.collection = self.client.get_or_create_collection(
            name=f"kb-{namespace[:32]}",
            embedding_function=None,
            metadata={"hnsw:space": "cosine"},
        )
        self.vector_chunks = {}
        vector_texts = {}
        for chunk in self.chunks:
            for window in embedding_windows(str(chunk["path"]), str(chunk["content"])):
                identity = f"windows-v1\0{chunk['path']}\0{chunk['chunk_id']}\0{window}"
                key = hashlib.sha256(identity.encode()).hexdigest()
                self.vector_chunks[key] = chunk
                vector_texts[key] = window
        existing = set(self.collection.get(include=[])["ids"])
        missing = [key for key in self.vector_chunks if key not in existing]
        for start in range(0, len(missing), 64):
            ids = missing[start:start + 64]
            chunks = [self.vector_chunks[key] for key in ids]
            embeddings = list(self.encoder.embed([vector_texts[key] for key in ids]))
            self.collection.add(
                ids=ids,
                embeddings=[vector.tolist() for vector in embeddings],
                metadatas=[{"path": chunk["path"], "chunk_id": chunk["chunk_id"]} for chunk in chunks],
            )
        stale = existing - self.vector_chunks.keys()
        if stale:
            self.collection.delete(ids=sorted(stale))

    def _search(self, query: str, limit: int = 5, *, trace=None) -> list[dict]:
        started = perf_counter()
        if not query.strip() or not self.chunks or limit <= 0:
            _record_retrieval_stage(trace, "vector", started, [], min_similarity=self.min_similarity,
                                    queried_windows=0, window_queries=0, filtered_windows=0)
            return []
        candidates = min(len(self.chunks), max(limit, 20) if self.mode == "hybrid" else limit)
        vector = next(iter(self.encoder.query_embed(query)))

        _record_retrieval_stage(trace, "embedding", started, [])
        started = perf_counter()
        # Multiple windows can belong to one source. Widen until enough distinct
        # chunks are available, rather than letting one long chunk fill Top-N.
        # All source chunks require all windows, so skip repeated widening.
        count = (len(self.vector_chunks) if candidates == len(self.chunks)
                 else min(len(self.vector_chunks), candidates))
        window_queries = 0
=======
        count = min(len(self.vector_chunks), candidates)
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2
        while True:
            result = self.collection.query(
                query_embeddings=[vector.tolist()], n_results=count, include=["distances"]
            )
            window_queries += 1
            distinct = {(self.vector_chunks[key]["path"], self.vector_chunks[key]["chunk_id"])
                        for key in result["ids"][0]}
            if len(distinct) >= candidates or count == len(self.vector_chunks):
                break
            count = min(len(self.vector_chunks), count * 2)
        semantic = []
        seen = set()
        for key, distance in zip(result["ids"][0], result["distances"][0]):
            similarity = 1 - distance
            if similarity >= self.min_similarity:
                chunk = self.vector_chunks[key]
                source = (chunk["path"], chunk["chunk_id"])
                if source in seen:
                    continue
                seen.add(source)
                semantic.append({
                    "path": chunk["path"], "chunk_id": chunk["chunk_id"],
                    "score": round(similarity, 6), "preview": str(chunk["content"])[:120],
                })
        semantic = semantic[:candidates]
        if trace is not None:
            _record_retrieval_stage(
                trace, "vector", started, semantic, min_similarity=self.min_similarity,
                candidate_limit=candidates, queried_windows=count, window_queries=window_queries,
                filtered_windows=sum(1 - distance < self.min_similarity for distance in result["distances"][0]),
                best_similarity=round(1 - result["distances"][0][0], 6),
            )
        if self.mode == "vector":
            return semantic[:limit]
        lexical = super()._search(query, limit=candidates, trace=trace)
        started = perf_counter()
        rank_constant = 60
        scores, items = {}, {}
        for ranking in (lexical, semantic):
            for rank, item in enumerate(ranking, 1):
                key = (item["path"], item["chunk_id"])
                items[key] = item
                scores[key] = scores.get(key, 0) + 1 / (rank_constant + rank)
        results = [
            {**items[key], "score": round(scores[key], 6)}
            for key in sorted(scores, key=scores.get, reverse=True)[:limit]
        ]
        _record_retrieval_stage(trace, "rrf", started, results, rank_constant=rank_constant)
        return results


def add_retrieval_arguments(parser):
    parser.add_argument("--search-mode", choices=("keyword", "bm25", "vector", "hybrid"), default="keyword")
    parser.add_argument("--index-dir", type=Path, default=CACHE_DIR / "index")
    parser.add_argument("--embedding-cache", type=Path, default=CACHE_DIR / "models")
    parser.add_argument("--min-similarity", type=float, default=0.48)
    parser.add_argument("--chunk-size", type=int, default=CHUNK_SIZE)
    parser.add_argument("--chunk-overlap", type=int, default=CHUNK_OVERLAP)


def load_tools(args):
    chunk_options = {
        "chunk_size": args.chunk_size,
        "chunk_overlap": args.chunk_overlap,
    }
    if args.search_mode == "keyword":
        return KnowledgeTools(args.docs, **chunk_options)
    if args.search_mode == "bm25":
        return BM25KnowledgeTools(args.docs, **chunk_options)
    return VectorKnowledgeTools(
        args.docs, args.index_dir, mode=args.search_mode,
        min_similarity=args.min_similarity, embedding_cache=args.embedding_cache,
        **chunk_options,
    )


def main():
    parser = argparse.ArgumentParser(description="Download the local embedding model without sending documents")
    parser.add_argument("--download-model", action="store_true", required=True)
    parser.add_argument("--embedding-cache", type=Path, default=CACHE_DIR / "models")
    parser.add_argument("--model-source", choices=("huggingface", "modelscope"), default="huggingface")
    args = parser.parse_args()
    if args.model_source == "modelscope":
        download_modelscope(args.embedding_cache)
        load_encoder(args.embedding_cache)
    else:
        load_encoder(args.embedding_cache, download=True)
    print(f"Embedding model cached: {MODEL_NAME}")


if __name__ == "__main__":
    main()
