"""Evaluation helpers.

The notebook in `notebooks/eval.ipynb` drives the flow; this module holds the
metric functions and the cheap retrieval-only path so the metric logic is
unit-testable and reusable.

Metrics:
- Retrieval hit-rate@k: for each non-refusal question, did the expected
  10-K Item appear in the top-k retrieved chunks?
- Answer correctness (auto-graded): does the answer contain >= `threshold`
  fraction of the expected keywords (case-insensitive substring)? This is a
  rough proxy for correctness; the hand-graded column in the notebook is
  authoritative.
- Refusal accuracy: for refusal questions, did the system return the
  canonical "I couldn't find this in the filing." string?
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .engine import Engine
from .retrieve import retrieve


@dataclass
class EvalCase:
    id: str
    ticker: str
    year: int
    question: str
    expected_section: str | None
    expected_keywords: list[str]
    is_refusal: bool
    notes: str = ""


def load_cases(path: str | Path) -> list[EvalCase]:
    raw = json.loads(Path(path).read_text())
    return [EvalCase(**r) for r in raw]


def hit(case: EvalCase, retrieved_sections: list[str]) -> bool | None:
    if case.is_refusal or case.expected_section is None:
        return None
    return case.expected_section in retrieved_sections


def keyword_recall(case: EvalCase, answer: str) -> float | None:
    if not case.expected_keywords:
        return None
    answer_lower = answer.lower()
    hits = sum(1 for kw in case.expected_keywords if kw.lower() in answer_lower)
    return hits / len(case.expected_keywords)


def correct(case: EvalCase, answer: str, threshold: float = 0.5) -> bool | None:
    r = keyword_recall(case, answer)
    if r is None:
        return None
    return r >= threshold


_REFUSAL_PHRASES = (
    "couldn't find this in the filing",      # canonical (prompt-mandated)
    "couldn't find any mention",
    "i couldn't find",
    "not in the filing",
    "not mentioned in",
    "is not provided in",
    "does not provide",
    "no information about",
)


def refused_strict(answer: str) -> bool:
    return "couldn't find this in the filing" in answer.lower()


def refused_lenient(answer: str) -> bool:
    a = answer.lower()
    return any(p in a for p in _REFUSAL_PHRASES)


def refused(answer: str) -> bool:
    return refused_lenient(answer)


def refusal_correct(case: EvalCase, answer: str) -> bool | None:
    if not case.is_refusal:
        return None
    return refused_lenient(answer)


def run_retrieval_only(engine: Engine, case: EvalCase, top_k: int) -> dict[str, Any]:
    result = retrieve(
        case.question,
        case.ticker,
        case.year,
        embedder=engine.embedder,
        store=engine.store,
        top_k=top_k,
        similarity_floor=engine.cfg.similarity_floor,
    )
    return {
        "id": case.id,
        "top_k": top_k,
        "top_similarity": round(result.top_similarity, 3),
        "refused_by_floor": result.refused,
        "retrieved_sections": [c.metadata["section"] for c in result.chunks],
    }


def run_full(engine: Engine, case: EvalCase) -> dict[str, Any]:
    t0 = time.time()
    out = engine.answer_one(case.ticker, case.year, case.question)
    out["id"] = case.id
    out["elapsed_sec"] = round(time.time() - t0, 1)
    return out
