"""FastAPI service: two endpoints + health.

`/ask` is optimized for latency — one question, one round trip. `/ask-batch`
amortizes embedding overhead across many questions in a single call; useful
for running a fixed due-diligence checklist of N questions against a filing
in one shot. Generation is sequential either way because Ollama serves one
inference at a time, so /ask-batch saves ~the embedding+retrieval portion,
not the LLM portion. Be honest about that in the README.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .engine import Engine

log = logging.getLogger(__name__)

_engine: Engine | None = None


@asynccontextmanager
async def _lifespan(app: FastAPI):
    global _engine
    _engine = Engine()
    log.info("FilingLens engine ready.")
    yield


app = FastAPI(
    title="FilingLens",
    version="0.0.1",
    description=(
        "Retrieval-augmented Q&A over SEC 10-K filings with cited sources."
    ),
    lifespan=_lifespan,
)


class AskRequest(BaseModel):
    ticker: str = Field(..., examples=["AAPL"])
    year: int = Field(..., examples=[2023])
    question: str = Field(..., examples=["What are the main supply chain risks?"])


class SourceItem(BaseModel):
    ticker: str
    fiscal_year: int
    section: str
    section_label: str
    source_url: str
    similarity: float
    snippet: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceItem]
    top_similarity: float
    refused: bool


class AskBatchRequest(BaseModel):
    queries: list[AskRequest] = Field(..., min_length=1)


class AskBatchResponse(BaseModel):
    results: list[AskResponse]


@app.get("/health")
def health() -> dict[str, Any]:
    if _engine is None:
        raise HTTPException(503, "Engine not initialized.")
    return {
        "status": "ok",
        "llm_provider": _engine.cfg.llm_provider,
        "llm_model": _engine.cfg.llm_model,
        "embedding_model": _engine.cfg.embedding_model,
        "vector_store": _engine.cfg.vector_store,
        "stored_chunks": _engine.store.count(),
    }


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> dict[str, Any]:
    if _engine is None:
        raise HTTPException(503, "Engine not initialized.")
    return _engine.answer_one(req.ticker, req.year, req.question)


@app.post("/ask-batch", response_model=AskBatchResponse)
def ask_batch(req: AskBatchRequest) -> dict[str, Any]:
    if _engine is None:
        raise HTTPException(503, "Engine not initialized.")
    queries = [
        {"ticker": q.ticker, "year": q.year, "question": q.question}
        for q in req.queries
    ]
    return {"results": _engine.answer_many(queries)}
