# FilingLens

**Retrieval-augmented Q&A over SEC 10-K filings, with cited sources.**

Ask a plain-English question about a public company's annual report and get a grounded, cited answer in seconds — instead of spending 30–45 minutes hunting through a 200-page PDF.

> **Status:** Milestone 3 complete — FastAPI service is up. `python -m filinglens serve` exposes `/ask` (real-time), `/ask-batch` (batched, amortizes embedding overhead), and `/health`. Evaluation is next (see [Roadmap](#roadmap)).

---

## The problem this solves

I am an Investment Research Analyst for the Boston University Finance & Investment Club. The slow part of equity research isn't the math — it's that a single 10-K runs 100–200 pages of dense legal and financial language. Finding the three sentences that actually matter — a buried risk factor, a change in revenue recognition, a litigation contingency — takes 30–45 minutes of Ctrl+F and skimming per company. We cover 10+ companies. That doesn't scale, and analysts miss things.

FilingLens lets an analyst ask a plain-English question and get a cited answer grounded in the actual filing text, in seconds. It is a workflow tool for a real, lived bottleneck.

### Who would use this

- Student investment clubs and individual retail investors who can't justify a $10K+/year AlphaSense seat.
- Small RIAs and compliance teams doing initial due diligence on public companies.
- Anyone learning fundamental analysis who needs to navigate filings without losing a weekend.

Commercial analogues (AlphaSense, Hebbia, Bloomberg's document tools, BamSEC) validate the market. FilingLens is a lightweight, transparent, open version of that pattern.

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │  Ingestion (one-time, per filing)        │
                    │  SEC EDGAR API  →  raw 10-K HTML/text    │
                    │     → clean & section-split              │
                    │     → LangChain chunk (recursive,        │
                    │       ~800 tokens, 100 overlap)          │
                    │     → embed (HF sentence-transformers)   │
                    │     → store vectors + metadata in        │
                    │       Chroma (dev) / Weaviate (Docker)   │
                    └─────────────────────────────────────────┘
                                      │
                                      ▼
   User question ──► FastAPI ──► Retriever (top-k by vector similarity,
                                  filtered by company + filing year via
                                  metadata)
                                      │
                                      ▼
                          LangChain prompt assembly
                          (system prompt + retrieved chunks
                           + question; instruction: "answer
                           ONLY from context, cite sections,
                           refuse if not present")
                                      │
                                      ▼
                          LLM (instruction-tuned)
                                      │
                                      ▼
                    Answer + cited source chunks (section + URL)
                                      │
                                      ▼
                    Returned as JSON  ──►  optional Streamlit chat UI
```

### Key design decisions

- **Metadata-filtered retrieval.** Every chunk carries `{ticker, fiscal_year, section, source_url}`. A query for Apple's 2023 supply-chain risk won't pull Microsoft's 2021 chunks. This is a real retrieval-quality lever.
- **Refusal over hallucination.** If retrieved similarity falls below a threshold, the system says *"I couldn't find this in the filing"* rather than guessing. In a financial context, a confident wrong answer is worse than "not found."
- **Citations on every answer.** Each response returns the source section and URL. This is what makes the system trustworthy enough to use, not a toy.
- **RAG, not fine-tuning.** Filings update quarterly and the corpus grows. RAG lets us add a new 10-K by embedding and inserting — no retraining. And RAG gives us citations, which fine-tuning can't.

---

## Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python ≥3.11 | Standard, broad library support |
| Data | SEC EDGAR (`data.sec.gov` JSON API + 10-K HTML) | Free, real, legally public |
| Parsing | `requests` + `BeautifulSoup` | Robust HTML cleaning of 10-K filings |
| Orchestration | **LangChain** | Splitters, retrievers, LCEL prompt chain |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (Hugging Face) | Free, runs on CPU, strong baseline |
| Vector store | **Chroma** (local dev) — **Weaviate** via Docker (production path) | Chroma for zero-install dev; Weaviate when scale matters |
| LLM | Instruction model (provider TBD); local fallback `google/flan-t5-large` | RAG works with any instruction-tuned model |
| Serving | **FastAPI** + `uvicorn` | `/ask` (real-time) and `/ask-batch` (batched) endpoints |
| UI (optional) | **Streamlit** | Chat interface for demos |
| Evaluation | Jupyter notebook + hand-labeled Q&A | Real numbers, not vibes |
| Containerization | `docker-compose` (app + Weaviate) | One-command standup |

---

## Quick start

> Most commands below are stubs until later milestones land. Setup steps work today.

### 1. Install

```bash
git clone <this-repo> filinglens
cd filinglens
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2. Configure

Copy the env template and set your EDGAR User-Agent (SEC requires identifying yourself — they block anonymous traffic):

```bash
cp .env.example .env
# Edit .env: set SEC_EDGAR_USER_AGENT="Your Name your.email@example.com"
```

### 3. Use the CLI

```bash
python -m filinglens --help

# Once Milestone 1 lands:
python -m filinglens ingest --ticker AAPL --year 2023

# Once Milestone 2 lands:
python -m filinglens ask --ticker AAPL --year 2023 "What are the main supply chain risks?"

# Once Milestone 3 lands:
python -m filinglens serve --port 8000
# In another shell:
# curl -X POST localhost:8000/ask -H 'content-type: application/json' \
#   -d '{"ticker":"AAPL","year":2023,"question":"What are the main supply chain risks?"}'
```

### 4. Run Weaviate locally (optional, for the production path)

```bash
docker compose up -d weaviate
```

---

## Roadmap

Build proceeds in milestones, each with a runnable deliverable.

- [x] **M0 — Scaffold.** Repo, requirements, docker-compose, CLI skeleton.
- [x] **M1 — Ingestion.** EDGAR client + 10-K section splitter (Items 1, 1A, 7, 8) with back-matter financials fallback for filers (NVDA) that defer Item 8 to a separate exhibits section. LangChain recursive chunker, sentence-transformers embeddings, Chroma persistence with `{ticker, fiscal_year, section, source_url}` metadata. **Verified:** 1,409 chunks across AAPL/MSFT/NVDA FY2023, every (ticker × section) cell populated.
- [x] **M2 — Retrieval + generation.** Chroma retrieval filtered by `ticker`+`fiscal_year` so cross-company contamination is impossible. Grounded prompt with strict "answer-only-from-context, cite sections, refuse if absent" instruction. Similarity-floor refusal (default 0.25 cosine). LLM served by local Ollama + Llama 3.2 3B; provider abstraction in `filinglens/llm.py` makes swapping to Anthropic/OpenAI/watsonx a one-class change.
- [x] **M3 — API.** FastAPI service with `/ask` (real-time, one question), `/ask-batch` (list of questions; embeddings batched, retrieval per-query, generation sequential — Ollama serves one inference at a time), and `/health` (reports model + chunk count). Engine class loads embedder, store, and LLM once at startup. On 8 GB M3 with Llama 3.2 3B: single `/ask` ~45s, dominated by generation; batch saves the embedding + retrieval portion (~0.5s/query) but not generation. The win for batch is bigger on hosted LLMs where token billing makes batched embedding cheap.
- [ ] **M4 — Evaluation.** 15–20 hand-labeled Q&A, hit-rate / correctness / refusal accuracy, chunk-size ablation.
- [ ] **M5 — Streamlit UI (optional).** Chat box + company/year filters + expandable citations.
- [ ] **M6 — Docs.** Polished README with real eval numbers, `USAGE.md` for non-technical users, limitations + next steps.

---

## Evaluation

*(Will be filled in after Milestone 4 with real numbers.)*

| Configuration | Retrieval hit-rate @5 | Answer correctness | Refusal accuracy |
|---|---|---|---|
| chunk=500, k=3 | — | — | — |
| chunk=800, k=5 (default) | — | — | — |
| chunk=1200, k=5 | — | — | — |

---

## Limitations & next steps

*(Placeholder — to be expanded after M4 with real findings.)*

Known limitations to investigate:
- Pure vector search struggles on numerical tables in financial statements. Likely fix: hybrid keyword + vector retrieval.
- No multi-document reasoning yet (e.g., "compare Apple's 2022 and 2023 supply-chain risk language").
- Eval set is small (15–20 questions). Future: LLM-as-judge for scale.
- No fine-tuning: format consistency could be improved by a small instruction-tune on output structure, but knowledge stays in the retriever.

---

## Repository layout

```
filinglens/
├── README.md                ← you are here
├── USAGE.md                 ← short, non-technical user guide (M6)
├── requirements.txt
├── pyproject.toml           ← so `pip install -e .` works
├── docker-compose.yml       ← Weaviate service (app service stubbed for M3)
├── .env.example
├── filinglens/              ← Python package
│   ├── __init__.py
│   ├── __main__.py          ← `python -m filinglens` entry point
│   └── cli.py               ← argparse dispatcher (ingest / ask / serve)
├── notebooks/               ← eval.ipynb lands here in M4
├── data/
│   ├── raw/                 ← downloaded 10-K HTML
│   └── chroma/              ← local vector store (gitignored)
└── tests/
```

---

## License

MIT (planned). See `LICENSE` once added.
