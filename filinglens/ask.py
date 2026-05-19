"""Thin CLI orchestrator. The real work lives in `engine.Engine`."""

from __future__ import annotations

from typing import Any

from .engine import Engine


def answer_question(ticker: str, fiscal_year: int, question: str) -> dict[str, Any]:
    return Engine().answer_one(ticker, fiscal_year, question)
