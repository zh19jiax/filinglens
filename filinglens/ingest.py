"""End-to-end ingestion pipeline: EDGAR -> text -> chunks -> vectors -> store.

Usage:
    python -m filinglens ingest --ticker AAPL --year 2023
"""

from __future__ import annotations

import hashlib
import logging

from .chunk import chunk_text
from .config import load_config
from .edgar import EdgarClient
from .embed import Embedder
from .parse import html_to_text, split_into_items
from .store import Chunk, ChromaStore

log = logging.getLogger(__name__)


def ingest_filing(ticker: str, fiscal_year: int) -> dict:
    cfg = load_config()
    log.info("Ingesting %s FY%d", ticker, fiscal_year)

    edgar = EdgarClient(cfg.sec_user_agent)
    filing = edgar.find_10k(ticker, fiscal_year)
    log.info("Found filing: %s (filed %s)", filing.url, filing.filing_date)

    html = edgar.download_filing_html(filing)
    log.info("Downloaded %d bytes of HTML.", len(html))

    text = html_to_text(html)
    log.info("Cleaned to %d chars of plain text.", len(text))

    sections = split_into_items(text)
    log.info("Found %d target section(s): %s", len(sections), [s.item for s in sections])

    if not sections:
        raise RuntimeError(
            "No 10-K Items were extracted. The filing HTML may be in an "
            "unexpected format — inspect data/raw output to investigate."
        )

    embedder = Embedder(cfg.embedding_model)
    store = ChromaStore(cfg.chroma_dir)

    total_chunks = 0
    for section in sections:
        pieces = chunk_text(section.text, cfg.chunk_size, cfg.chunk_overlap)
        if not pieces:
            continue
        embeddings = embedder.embed(pieces)
        chunks: list[Chunk] = []
        for i, (piece, vec) in enumerate(zip(pieces, embeddings)):
            chunks.append(
                Chunk(
                    id=_chunk_id(filing.ticker, filing.fiscal_year, section.item, i),
                    text=piece,
                    embedding=vec,
                    metadata={
                        "ticker": filing.ticker,
                        "fiscal_year": filing.fiscal_year,
                        "section": section.item,
                        "section_label": section.label,
                        "source_url": filing.url,
                        "filing_date": filing.filing_date,
                        "report_date": filing.report_date,
                        "chunk_index": i,
                    },
                )
            )
        store.upsert(chunks)
        total_chunks += len(chunks)
        log.info("  %s (%s): %d chunks stored", section.item, section.label, len(chunks))

    return {
        "ticker": filing.ticker,
        "fiscal_year": filing.fiscal_year,
        "filing_url": filing.url,
        "filing_date": filing.filing_date,
        "report_date": filing.report_date,
        "sections": [s.item for s in sections],
        "chunks_added": total_chunks,
        "store_total": store.count(),
    }


def _chunk_id(ticker: str, year: int, section: str, index: int) -> str:
    raw = f"{ticker}|{year}|{section}|{index}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
