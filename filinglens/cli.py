"""Command-line dispatcher for FilingLens.

Subcommands are stubs in Milestone 0 — they print what they will do and the
milestone in which they get wired up. Keeping the surface stable now means the
help output and shell muscle memory don't change between milestones.
"""

from __future__ import annotations

import argparse
import sys


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filinglens",
        description=(
            "FilingLens — retrieval-augmented Q&A over SEC 10-K filings "
            "with cited sources."
        ),
    )
    parser.add_argument(
        "--version", action="store_true", help="Print version and exit."
    )

    sub = parser.add_subparsers(dest="command")

    # ingest -----------------------------------------------------------------
    p_ingest = sub.add_parser(
        "ingest",
        help="Download a 10-K from SEC EDGAR, chunk, embed, and store.",
        description=(
            "Fetch a single 10-K from EDGAR, split into 10-K Items, "
            "embed with sentence-transformers, and write to the vector store. "
            "Implemented in Milestone 1."
        ),
    )
    p_ingest.add_argument("--ticker", required=True, help="Company ticker, e.g. AAPL.")
    p_ingest.add_argument(
        "--year", required=True, type=int, help="Fiscal year of the 10-K."
    )

    # ask --------------------------------------------------------------------
    p_ask = sub.add_parser(
        "ask",
        help="Ask a question against ingested filings.",
        description=(
            "Run one question through the retrieval + grounded-generation "
            "pipeline. Returns answer + cited sources. Implemented in M2."
        ),
    )
    p_ask.add_argument("--ticker", required=True)
    p_ask.add_argument("--year", required=True, type=int)
    p_ask.add_argument("question", help="Plain-English question.")

    # serve ------------------------------------------------------------------
    p_serve = sub.add_parser(
        "serve",
        help="Run the FastAPI service (real-time + batch endpoints).",
        description="Start the FastAPI service. Implemented in Milestone 3.",
    )
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", default=8000, type=int)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.version:
        from filinglens import __version__

        print(f"filinglens {__version__}")
        return 0

    if args.command == "ingest":
        print(
            f"[stub] Would ingest {args.ticker} FY{args.year} 10-K "
            f"from EDGAR. Implemented in Milestone 1."
        )
        return 0

    if args.command == "ask":
        print(
            f"[stub] Would answer about {args.ticker} FY{args.year}: "
            f"{args.question!r}. Implemented in Milestone 2."
        )
        return 0

    if args.command == "serve":
        print(
            f"[stub] Would serve FastAPI on {args.host}:{args.port}. "
            f"Implemented in Milestone 3."
        )
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
