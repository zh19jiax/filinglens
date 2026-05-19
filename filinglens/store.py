"""Vector store interface.

Chroma in persistent mode (data on disk under `data/chroma/`) is the local
dev default. A Weaviate-backed implementation will land here in a later
milestone, gated by `VECTOR_STORE=weaviate` in `.env`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb

log = logging.getLogger(__name__)

_COLLECTION = "filinglens"


@dataclass
class Chunk:
    id: str
    text: str
    embedding: list[float]
    metadata: dict[str, Any]


class ChromaStore:
    def __init__(self, persist_dir: Path):
        persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert(self, chunks: list[Chunk]) -> None:
        if not chunks:
            return
        self.collection.upsert(
            ids=[c.id for c in chunks],
            embeddings=[c.embedding for c in chunks],
            metadatas=[c.metadata for c in chunks],
            documents=[c.text for c in chunks],
        )

    def count(self) -> int:
        return self.collection.count()
