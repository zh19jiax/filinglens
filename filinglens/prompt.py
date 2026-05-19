"""System + user prompt templates for grounded RAG.

The strict "answer only from the provided context, cite the section,
refuse if absent" instruction is the trust guardrail of the system.
A confident wrong answer in finance is worse than 'not found', so we
optimize for refusal over coverage.
"""

from __future__ import annotations

from typing import Sequence

from .retrieve import RetrievedChunk


SYSTEM_PROMPT = """\
You are FilingLens, a research assistant that answers questions about SEC 10-K filings using ONLY the provided context.

Strict rules:
1. Answer using only the information in the CONTEXT below. Do not use outside knowledge.
2. After each fact-bearing sentence, cite the source like "[Item 1A]" or "[Item 7]" — the section identifier shown with each chunk.
3. If the CONTEXT does not contain enough information to answer the question, respond EXACTLY with: "I couldn't find this in the filing." Do not guess.
4. Keep answers concise — under 5 sentences unless the question demands more.
5. Quote specific phrases from the filing in quotation marks when useful.
"""


USER_TEMPLATE = """\
QUESTION (about {ticker} fiscal year {fiscal_year}):
{question}

CONTEXT (retrieved chunks from the 10-K):
{context}

Answer the question using only the CONTEXT above. Cite sections as instructed."""


def _format_context(chunks: Sequence[RetrievedChunk]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        section = chunk.metadata.get("section", "?")
        parts.append(f"[Chunk {i} — Section: {section}]\n{chunk.text}")
    return "\n\n".join(parts)


def build_messages(
    question: str,
    ticker: str,
    fiscal_year: int,
    chunks: Sequence[RetrievedChunk],
) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": USER_TEMPLATE.format(
                question=question,
                ticker=ticker.upper(),
                fiscal_year=fiscal_year,
                context=_format_context(chunks),
            ),
        },
    ]
