"""Command-line dispatcher for FilingLens."""

from __future__ import annotations

import argparse
import json
import logging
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
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable INFO-level logging."
    )

    sub = parser.add_subparsers(dest="command")

    p_ingest = sub.add_parser(
        "ingest",
        help="Download a 10-K from SEC EDGAR, chunk, embed, and store.",
        description=(
            "Fetch a single 10-K from EDGAR, split into 10-K Items, "
            "embed with sentence-transformers, and write to the vector store."
        ),
    )
    p_ingest.add_argument("--ticker", required=True, help="Company ticker, e.g. AAPL.")
    p_ingest.add_argument(
        "--year", required=True, type=int, help="Fiscal year of the 10-K."
    )

    p_ask = sub.add_parser(
        "ask",
        help="Ask a question against ingested filings.",
        description=(
            "Retrieve chunks from the vector store (filtered by ticker + "
            "fiscal year), assemble a grounded prompt, and return a cited "
            "answer. Refuses with 'I couldn't find this in the filing' if "
            "top similarity falls below the floor in .env."
        ),
    )
    p_ask.add_argument("--ticker", required=True)
    p_ask.add_argument("--year", required=True, type=int)
    p_ask.add_argument("question", help="Plain-English question.")

    p_serve = sub.add_parser(
        "serve",
        help="Run the FastAPI service (real-time + batch endpoints).",
        description="Implemented in Milestone 3.",
    )
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", default=8000, type=int)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.verbose:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)-5s %(name)s — %(message)s",
            datefmt="%H:%M:%S",
        )

    if args.version:
        from filinglens import __version__

        print(f"filinglens {__version__}")
        return 0

    if args.command == "ingest":
        from filinglens.ingest import ingest_filing

        result = ingest_filing(args.ticker, args.year)
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "ask":
        from filinglens.ask import answer_question

        result = answer_question(args.ticker, args.year, args.question)
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "filinglens.api:app",
            host=args.host,
            port=args.port,
            log_level="info",
        )
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
