"""Retrieval against Chroma with metadata filtering.

A user question like "What are Apple's supply chain risks?" should never
pull Microsoft or Nvidia chunks even if the embeddings are similar. We
enforce that by filtering on `ticker` and `fiscal_year` metadata at query
time — the embedding model only ranks within the candidate set.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from .embed import Embedder
from .store import ChromaStore

log = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    text: str
    metadata: dict[str, Any]
    similarity: float  # cosine similarity in [0, 1]; higher = closer match


@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk]
    top_similarity: float
    refused: bool


def retrieve(
    question: str,
    ticker: str,
    fiscal_year: int,
    *,
    embedder: Embedder,
    store: ChromaStore,
    top_k: int,
    similarity_floor: float,
) -> RetrievalResult:
    qvec = embedder.embed([question])[0]
    where = {
        "$and": [
            {"ticker": {"$eq": ticker.upper()}},
            {"fiscal_year": {"$eq": fiscal_year}},
        ]
    }
    raw = store.collection.query(
        query_embeddings=[qvec],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    docs = raw["documents"][0]
    metas = raw["metadatas"][0]
    dists = raw["distances"][0]

    # Chroma's "cosine" space returns 1 - cosine_similarity for unit-normalized
    # vectors. Our embedder normalizes, so similarity = 1 - distance.
    sims = [max(0.0, 1.0 - d) for d in dists]

    chunks = [
        RetrievedChunk(text=d, metadata=m, similarity=s)
        for d, m, s in zip(docs, metas, sims)
    ]
    top = sims[0] if sims else 0.0
    return RetrievalResult(
        chunks=chunks,
        top_similarity=top,
        refused=(top < similarity_floor) or not chunks,
    )
