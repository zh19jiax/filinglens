# Using FilingLens — a guide for analysts

*The technical setup README is `README.md`. This page is for the person who just wants to use the tool.*

## What FilingLens does, in one sentence

You point it at a public company's annual report (the 10-K). You ask plain-English questions. It gives you an answer **and the exact section of the filing where the answer came from**, so you can verify everything yourself.

## What it does NOT do

- It does not give investment advice.
- It does not predict stock prices.
- It does not invent answers. If the filing doesn't contain the information, it will tell you **"I couldn't find this in the filing"** rather than guess.
- It does not look at filings outside the ones that have been loaded.

## What's loaded right now

Three fiscal-year-2023 10-Ks:

| Company | Ticker | Fiscal year end |
|---|---|---|
| Apple | AAPL | September 30, 2023 |
| Microsoft | MSFT | June 30, 2023 |
| NVIDIA | NVDA | January 29, 2023 |

For each of those, FilingLens has read four sections that cover most analyst questions:

- **Item 1 — Business** (what the company does, segments, products)
- **Item 1A — Risk Factors** (what could go wrong)
- **Item 7 — Management's Discussion & Analysis** (management's narrative on the year's results)
- **Item 8 — Financial Statements** (the actual income statement, balance sheet, cash flows, and notes)

## How to ask a question

**Option A — chat UI (recommended for non-technical use).** From the project directory:

```bash
.venv/bin/streamlit run filinglens/ui.py
# then open http://localhost:8501 in your browser
```

Pick the company and year in the left sidebar, type your question in the chat box, and the answer appears with its citations as an expandable card. Click "Open on SEC EDGAR" inside any citation to jump to the actual filing.

**Option B — command line.** For one-off queries or when you want the raw JSON:

```bash
.venv/bin/python -m filinglens ask --ticker AAPL --year 2023 "What are Apple's main supply chain risks?"
```

You'll get back something like:

```json
{
  "answer": "Apple faces supply chain risks due to single-source outsourcing partners in Asia... [Item 1A]",
  "sources": [
    {
      "section": "Item 1A",
      "section_label": "Risk Factors",
      "source_url": "https://www.sec.gov/Archives/edgar/data/320193/.../aapl-20230930.htm",
      "similarity": 0.691,
      "snippet": "Apple Inc. | 2023 Form 10-K | 7 The Company relies on single-source outsourcing partners..."
    },
    ...
  ],
  "top_similarity": 0.691,
  "refused": false
}
```

Read the `answer`. If anything looks suspicious or you want to double-check, click the `source_url` in `sources` — it takes you straight to the SEC EDGAR page for the actual filing.

## Reading the output

- **`answer`** — the response, with `[Item X]` citations marking which section each fact came from.
- **`sources`** — the chunks the system actually retrieved, in similarity order (most relevant first). Each one has the section it came from and the EDGAR URL.
- **`top_similarity`** — a number between 0 and 1 measuring how well the top chunk matched your question. Higher = closer match. Below 0.25 = the system refuses to answer (default; tunable in `.env`).
- **`refused`** — `true` if the system chose not to answer. Always trust this over the `answer` field.

## Questions that work well

- *"What are the main business segments?"*
- *"What are the principal risks the company discloses?"*
- *"How did revenue change year over year?"*
- *"What were total net sales / total revenue?"*
- *"What does the company say about [competitor / regulation / specific technology]?"*

## Questions that don't work as well

- **Specific numbers from tables.** Financial figures embedded in tables (e.g., a specific line item from the balance sheet) are harder to retrieve than prose. The system can usually find them but the citation may not include the exact number. If you need a precise figure, click through to the filing.
- **Comparisons between companies.** Each question targets one company × year. To compare Apple and Microsoft, ask each separately and compare the answers yourself.
- **Forward-looking questions.** 10-Ks describe what already happened. They don't predict the future.
- **Granular operational data.** Things like average employee tenure in a sub-business unit, internal customer-satisfaction scores, or unreleased product pricing aren't disclosed in 10-Ks. The system should refuse on these.

## When to push back on the answer

- The answer doesn't include a citation. The system was told to cite — if it didn't, the answer may be model-generated rather than grounded. Re-ask with more specific terms.
- The `top_similarity` is barely above 0.25 (say, 0.27–0.35). The match was weak; verify by clicking through.
- The cited section doesn't match what you asked about. E.g., if you asked about financial results and the citation says "Item 1A" (Risk Factors), the system retrieved tangentially-related text. Re-ask or check the filing directly.

## Getting help

If something looks wrong, send the question + the answer + the citation back to the project maintainer. That's how the system improves.
