"""Embedding model wrapper.

Default is `sentence-transformers/all-MiniLM-L6-v2` — 384-dim vectors,
~80 MB on disk, runs on CPU. It's the standard "fast and good enough"
baseline and scores strongly on MTEB retrieval benchmarks at its size class.
"""

from __future__ import annotations

from typing import Sequence

from sentence_transformers import SentenceTransformer


class Embedder:
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.dim = (
            self.model.get_embedding_dimension()
            if hasattr(self.model, "get_embedding_dimension")
            else self.model.get_sentence_embedding_dimension()
        )

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self.model.encode(
            list(texts),
            convert_to_numpy=True,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        return vectors.tolist()
