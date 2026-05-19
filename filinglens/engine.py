"""Pipeline engine: load the heavy components once, reuse across requests.

The CLI's `answer_question` shortcut instantiates Embedder + Chroma + Llm
per invocation, which is fine for a one-shot command but wasteful for an
API server. The Engine class loads them once and exposes `answer_one` and
`answer_many`. FastAPI's lifespan hook holds a single Engine for the
process; the CLI instantiates a fresh one per command.
"""

from __future__ import annotations

import logging
from typing import Any

from .config import Config, load_config
from .embed import Embedder
from .llm import Llm, make_llm
from .prompt import build_messages
from .retrieve import RetrievedChunk, RetrievalResult, retrieve
from .store import ChromaStore

log = logging.getLogger(__name__)

_REFUSAL = "I couldn't find this in the filing."


class Engine:
    def __init__(self, cfg: Config | None = None):
        self.cfg = cfg or load_config()
        log.info("Loading embedder %s", self.cfg.embedding_model)
        self.embedder = Embedder(self.cfg.embedding_model)
        log.info("Opening Chroma at %s", self.cfg.chroma_dir)
        self.store = ChromaStore(self.cfg.chroma_dir)
        log.info(
            "Wiring LLM provider=%s model=%s",
            self.cfg.llm_provider,
            self.cfg.llm_model,
        )
        self.llm: Llm = make_llm(
            self.cfg.llm_provider, self.cfg.llm_model, self.cfg.ollama_url
        )

    def answer_one(self, ticker: str, fiscal_year: int, question: str) -> dict[str, Any]:
        result = retrieve(
            question,
            ticker,
            fiscal_year,
            embedder=self.embedder,
            store=self.store,
            top_k=self.cfg.top_k,
            similarity_floor=self.cfg.similarity_floor,
        )
        return self._compose(question, ticker, fiscal_year, result)

    def answer_many(self, queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Batched embedding for the question side, sequential retrieval + LLM.

        Embedding multiple questions in one call amortizes model overhead.
        Retrieval has to be per-query because every question may target a
        different (ticker, fiscal_year) filter. Generation is sequential
        because Ollama serves one inference at a time.
        """
        if not queries:
            return []
        question_texts = [q["question"] for q in queries]
        qvecs = self.embedder.embed(question_texts)

        out: list[dict[str, Any]] = []
        for q, qvec in zip(queries, qvecs):
            where = {
                "$and": [
                    {"ticker": {"$eq": q["ticker"].upper()}},
                    {"fiscal_year": {"$eq": q["year"]}},
                ]
            }
            raw = self.store.collection.query(
                query_embeddings=[qvec],
                n_results=self.cfg.top_k,
                where=where,
                include=["documents", "metadatas", "distances"],
            )
            docs = raw["documents"][0]
            metas = raw["metadatas"][0]
            sims = [max(0.0, 1.0 - d) for d in raw["distances"][0]]
            chunks = [
                RetrievedChunk(text=d, metadata=m, similarity=s)
                for d, m, s in zip(docs, metas, sims)
            ]
            top = sims[0] if sims else 0.0
            result = RetrievalResult(
                chunks=chunks,
                top_similarity=top,
                refused=(top < self.cfg.similarity_floor) or not chunks,
            )
            out.append(
                self._compose(q["question"], q["ticker"], q["year"], result)
            )
        return out

    def _compose(
        self,
        question: str,
        ticker: str,
        fiscal_year: int,
        result: RetrievalResult,
    ) -> dict[str, Any]:
        if result.refused:
            return {
                "answer": _REFUSAL,
                "sources": [],
                "top_similarity": round(result.top_similarity, 3),
                "refused": True,
            }
        messages = build_messages(question, ticker, fiscal_year, result.chunks)
        answer = self.llm.chat(messages).strip()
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
