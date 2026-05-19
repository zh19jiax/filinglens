# Using FilingLens — a guide for analysts (no coding needed)

*This is the short, plain-English guide. The technical README is in `README.md`.*

> **Status:** placeholder. Full guide lands in Milestone 6 once the system works end-to-end.

## What FilingLens does

You point it at a public company. It reads that company's most recent annual report (the 10-K — the long document companies file with the SEC every year). Then you ask it questions in normal English, and it gives you back an answer plus the exact section of the filing where it found it.

You can verify every answer because every answer comes with a citation.

## What FilingLens does NOT do

- It does not give investment advice.
- It does not predict stock prices.
- It does not invent answers. If the filing doesn't say it, FilingLens will tell you "not found in this filing" rather than guess.

## A typical workflow

1. Tell FilingLens which companies you're covering (e.g., "Apple, 2023").
2. Ask plain-English questions:
   - *"What are the main supply chain risks?"*
   - *"How does the company recognize revenue from services?"*
   - *"Did they disclose any material legal proceedings?"*
3. For each answer, click through the citation to read the surrounding context yourself before relying on it.

## Limits to keep in mind

- Numerical tables (the financial statements section) are harder for the system to retrieve well than prose. For specific numbers, double-check by clicking the citation.
- The system only knows about filings you've actually loaded. If you ask about a company you haven't ingested, it will say so.

## Getting help

If something doesn't look right, send the question + the answer back to the maintainer along with the citation. That's the fastest way to improve the system.
