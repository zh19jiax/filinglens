"""Centralized configuration loaded from `.env` / environment variables.

We read once at startup and pass a typed Config object through the pipeline
instead of letting modules re-read env on demand. Fail-fast on missing
required values so failures show up at the CLI boundary, not deep in
retrieval.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    sec_user_agent: str
    vector_store: str
    chroma_dir: Path
    weaviate_url: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    similarity_floor: float
    embedding_model: str
    llm_provider: str
    llm_model: str
    ollama_url: str


def load_config() -> Config:
    ua = os.environ.get("SEC_EDGAR_USER_AGENT", "").strip()
    if not ua or "your.email" in ua.lower():
        raise RuntimeError(
            "SEC_EDGAR_USER_AGENT must be set in .env to a real "
            "'Name email@example.com' string. SEC blocks anonymous traffic "
            "and the placeholder in .env.example will be rejected."
        )
    return Config(
        sec_user_agent=ua,
        vector_store=os.environ.get("VECTOR_STORE", "chroma"),
        chroma_dir=Path(os.environ.get("CHROMA_DIR", "./data/chroma")).resolve(),
        weaviate_url=os.environ.get("WEAVIATE_URL", "http://localhost:8080"),
        chunk_size=int(os.environ.get("CHUNK_SIZE", "800")),
        chunk_overlap=int(os.environ.get("CHUNK_OVERLAP", "100")),
        top_k=int(os.environ.get("TOP_K", "5")),
        similarity_floor=float(os.environ.get("SIMILARITY_FLOOR", "0.25")),
        embedding_model=os.environ.get(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        ),
        llm_provider=os.environ.get("LLM_PROVIDER", "ollama"),
        llm_model=os.environ.get("LLM_MODEL", "llama3.2:3b"),
        ollama_url=os.environ.get("OLLAMA_URL", "http://localhost:11434"),
    )
