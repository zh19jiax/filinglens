"""Orchestrator: question -> retrieve -> prompt -> generate -> cited answer.

Usage:
    python -m filinglens ask --ticker AAPL --year 2023 "What are the main supply chain risks?"
"""

from __future__ import annotations

import logging
from typing import Any

from .config import load_config
from .embed import Embedder
from .llm import make_llm
from .prompt import build_messages
from .retrieve import retrieve
from .store import ChromaStore

log = logging.getLogger(__name__)

_REFUSAL = "I couldn't find this in the filing."


def answer_question(ticker: str, fiscal_year: int, question: str) -> dict[str, Any]:
    cfg = load_config()
    log.info("Answering: %s FY%d — %r", ticker, fiscal_year, question)

    embedder = Embedder(cfg.embedding_model)
    store = ChromaStore(cfg.chroma_dir)

    result = retrieve(
        question,
        ticker,
        fiscal_year,
        embedder=embedder,
        store=store,
        top_k=cfg.top_k,
        similarity_floor=cfg.similarity_floor,
    )
    log.info(
        "Retrieved %d chunks; top similarity %.3f (floor %.3f)",
        len(result.chunks),
        result.top_similarity,
        cfg.similarity_floor,
    )

    if result.refused:
        return {
            "answer": _REFUSAL,
            "sources": [],
            "top_similarity": round(result.top_similarity, 3),
            "refused": True,
        }

    llm = make_llm(cfg.llm_provider, cfg.llm_model, cfg.ollama_url)
    messages = build_messages(question, ticker, fiscal_year, result.chunks)
    answer = llm.chat(messages).strip()

    sources = [
        {
            "ticker": c.metadata["ticker"],
            "fiscal_year": c.metadata["fiscal_year"],
            "section": c.metadata["section"],
            "section_label": c.metadata.get("section_label", ""),
            "source_url": c.metadata["source_url"],
            "similarity": round(c.similarity, 3),
            "snippet": c.text[:200] + ("..." if len(c.text) > 200 else ""),
        }
        for c in result.chunks
    ]
    return {
        "answer": answer,
        "sources": sources,
        "top_similarity": round(result.top_similarity, 3),
        "refused": False,
    }
