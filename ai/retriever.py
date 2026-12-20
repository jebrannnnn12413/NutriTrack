"""Rank local reference passages."""

import json
import os
from datetime import datetime

import numpy as np

from ai import rag_pipeline

MIN_SCORE = 0.30
TOP_K = 4


class NumpyIndex:
    """Exact inner-product search with plain NumPy."""

    backend = "numpy"
    file_name = "index.npy"

    def __init__(self, dimension=0):
        self.vectors = np.zeros((0, dimension), dtype="float32")

    def add(self, vectors):
        self.vectors = np.vstack([self.vectors, vectors]).astype("float32")

    def search(self, query_vector, how_many):
        scores = self.vectors @ query_vector
        order = np.argsort(-scores)[:how_many]
        return [(int(position), float(scores[position])) for position in order]

    def save(self, path):
        np.save(path, self.vectors)

    @classmethod
    def load(cls, path):
        index = cls()
        index.vectors = np.load(path)
        return index


class FaissIndex:
    """The same search using FAISS."""

    backend = "faiss"
    file_name = "index.faiss"

    def __init__(self, dimension=0, faiss_index=None):
        import faiss

        self._faiss = faiss
        self.index = faiss_index if faiss_index is not None else faiss.IndexFlatIP(dimension)

    def add(self, vectors):
        self.index.add(np.ascontiguousarray(vectors, dtype="float32"))

    def search(self, query_vector, how_many):
        how_many = min(how_many, self.index.ntotal)
        scores, positions = self.index.search(
            np.ascontiguousarray(query_vector.reshape(1, -1), dtype="float32"), how_many
        )
        return [
            (int(position), float(score))
            for position, score in zip(positions[0], scores[0])
            if position >= 0
        ]

    def save(self, path):
        self._faiss.write_index(self.index, path)

    @classmethod
    def load(cls, path):
        import faiss

        return cls(faiss_index=faiss.read_index(path))


def faiss_available():
    try:
        import faiss  # noqa: F401
    except ImportError:
        return False
    return True


def choose_index_class(prefer_faiss=True):
    if prefer_faiss and faiss_available():
        return FaissIndex
    return NumpyIndex


class KnowledgeBase:
    """Documents + vector index stored on disk. The index is rebuilt automatically when documents change."""

    def __init__(self, kb_folder, index_folder, embedder, index_class=None):
        self.kb_folder = kb_folder
        self.index_folder = index_folder
        self.embedder = embedder
        self.index_class = index_class if index_class is not None else choose_index_class()
        self.chunks = []
        self.index = None
        self.meta = {}
        self.problems = []

    def _meta_path(self):
        return os.path.join(self.index_folder, "meta.json")

    def _chunks_path(self):
        return os.path.join(self.index_folder, "chunks.json")

    def _index_path(self):
        return os.path.join(self.index_folder, self.index_class.file_name)

    def build(self):
        """Read the documents, split them, embed the chunks and save the index. Returns the number of chunks."""
        documents, self.problems = rag_pipeline.load_documents(self.kb_folder)
        chunks = rag_pipeline.build_chunks(documents)
        if len(chunks) == 0:
            self.chunks = []
            self.index = None
            raise ValueError("The knowledge base folder has no usable documents: " + self.kb_folder)
        texts = [rag_pipeline.chunk_text_for_embedding(chunk) for chunk in chunks]
        vectors = self.embedder.embed(texts)
        index = self.index_class(vectors.shape[1])
        index.add(vectors)

        os.makedirs(self.index_folder, exist_ok=True)
        index.save(self._index_path())
        with open(self._chunks_path(), "w", encoding="utf-8") as file:
            json.dump(chunks, file)
        meta = {
            "fingerprint": rag_pipeline.documents_fingerprint(self.kb_folder),
            "embedder": self.embedder.name,
            "backend": self.index_class.backend,
            "chunks": len(chunks),
            "documents": len(documents),
            "built_at": datetime.now().isoformat(timespec="seconds"),
        }
        with open(self._meta_path(), "w", encoding="utf-8") as file:
            json.dump(meta, file)
        self.chunks, self.index, self.meta = chunks, index, meta
        return len(chunks)

    def _saved_index_is_current(self):
        try:
            with open(self._meta_path(), "r", encoding="utf-8") as file:
                meta = json.load(file)
        except (OSError, ValueError):
            return None
        current = (
            meta.get("fingerprint") == rag_pipeline.documents_fingerprint(self.kb_folder)
            and meta.get("embedder") == self.embedder.name
            and meta.get("backend") == self.index_class.backend
            and os.path.exists(self._index_path())
            and os.path.exists(self._chunks_path())
        )
        return meta if current else None

    def ensure_ready(self):
        """Load the saved index if it matches the documents; otherwise build it. Returns the status dictionary."""
        if self.index is not None and self.chunks:
            return self.meta
        meta = self._saved_index_is_current()
        if meta is not None:
            try:
                with open(self._chunks_path(), "r", encoding="utf-8") as file:
                    self.chunks = json.load(file)
                self.index = self.index_class.load(self._index_path())
                self.meta = meta
                return meta
            except (OSError, ValueError, RuntimeError):
                pass
        self.build()
        return self.meta

    def search(self, question, top_k=TOP_K, min_score=MIN_SCORE):
        """
        The chunks most related to the question, best first. Each result is a chunk dictionary plus a "score".
        Chunks below min_score are dropped, so an unrelated question returns an empty list.
        """
        self.ensure_ready()
        vector = self.embedder.embed([question])[0]
        results = []
        for position, score in self.index.search(vector, top_k):
            if score >= min_score:
                chunk = dict(self.chunks[position])
                chunk["score"] = round(score, 3)
                results.append(chunk)
        return results

    def status(self):
        """Information for the app: documents, chunks, backend and whether an index exists."""
        documents = len(rag_pipeline.list_document_files(self.kb_folder))
        saved = self._saved_index_is_current()
        return {
            "documents": documents,
            "chunks": saved.get("chunks") if saved else None,
            "backend": self.index_class.backend,
            "embedder": self.embedder.name,
            "index_ready": saved is not None,
            "built_at": saved.get("built_at") if saved else None,
        }
