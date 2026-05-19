# FilingLens

**Retrieval-augmented Q&A over SEC 10-K filings, with cited sources.**

Ask a plain-English question about a public company's annual report and get a grounded, cited answer in seconds — instead of spending 30–45 minutes hunting through a 200-page PDF.

> **Status:** Milestones 0–5 complete — working RAG with cited answers, FastAPI endpoints, evaluated on 20 Q&A (100% retrieval hit-rate, 93.3% answer correctness, 100% refusal), and a Streamlit chat UI for interactive demos. Final docs polish (M6) optional.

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
| UI | **Streamlit** | Chat interface in `filinglens/ui.py` — sidebar picker, expandable citations, refusal warnings |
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

### 4. Optional: Streamlit chat UI

```bash
pip install -e ".[ui]"            # if you haven't already
streamlit run filinglens/ui.py
# open http://localhost:8501
```

Chat box on the right; sidebar has a company/year picker, sample questions, a system-info panel (model, embedder, chunk count), and a clear-chat button. Citations are expandable cards with direct EDGAR links.

### 5. Run Weaviate locally (optional, for the production path)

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
- [x] **M4 — Evaluation.** 20 hand-labeled Q&A in `data/eval/questions.json` (15 in-filing × 3 companies × 4 sections + 1 cross-cutting; 5 refusal). Metrics in `notebooks/eval.ipynb`. Headline numbers below — and notably, both failure cases are interpretable, not random noise.
- [x] **M5 — Streamlit UI.** `streamlit run filinglens/ui.py` — chat interface with company/year picker, sample questions, expandable citation cards, and a warning panel for refused questions. The engine is loaded once via `@st.cache_resource` so chat turns reuse the same in-memory pipeline.
- [ ] **M6 — Docs.** Polished README with real eval numbers, `USAGE.md` for non-technical users, limitations + next steps.

---

## Evaluation

20 hand-labeled Q&A pairs in `data/eval/questions.json` — 15 in-filing across `{AAPL, MSFT, NVDA}` × `{Item 1, 1A, 7, 8}`, plus 5 refusal cases whose information is *not* in any filing. Run end-to-end on Llama 3.2 3B via Ollama, sentence-transformers MiniLM-L6 embeddings, k=5 retrieval, similarity floor 0.25. Full notebook: [`notebooks/eval.ipynb`](notebooks/eval.ipynb).

### Headline metrics

| Metric | Result | Notes |
|---|---:|---|
| Retrieval hit-rate @ k=3 | **100%** (15/15) | Correct 10-K Item is in the top-3 retrieved chunks for every question. |
| Retrieval hit-rate @ k=5 | **100%** (15/15) | Default. |
| Retrieval hit-rate @ k=8 | **100%** (15/15) | No improvement from larger k — retrieval is already saturated on this set. |
| Answer correctness | **93.3%** (14/15) | Auto-grader: ≥50% of pre-registered keywords appear in the answer (case-insensitive). |
| Mean keyword recall | **77.8%** | Average fraction of expected keywords present per answer. |
| Refusal accuracy (lenient) | **100%** (5/5) | System refused every out-of-filing question. |
| Refusal accuracy (strict) | 80% (4/5) | Only counts the exact canonical wording — one case used paraphrased refusal. See note below. |
| Median latency | **20.9s** / query | Dominated by LLM generation on the 3B local model. |

### What the failure cases say

The eval surfaced two failures. Both are *informative*, not random noise — and they map to limitations the design anticipated:

**1. Numerical-table extraction is the weakest link.**
The one in-filing failure was `msft-total-revenue`. Retrieval was correct (top similarity 0.695, right section), but the model answered "$187,239M" instead of the true $211,915M. This is the predictable failure mode of pure vector RAG over financial statement tables: embeddings don't preserve table layout, and a 3B model paraphrases tables imperfectly. Fix paths: hybrid keyword+vector retrieval; structured table extraction at ingestion (parse the income statement once, store cells as structured rows); a stronger model for tabular Q&A.

**2. Strict refusal wording isn't reliably enforceable on a 3B model.**
The prompt asks for the literal string "I couldn't find this in the filing." Llama 3.2 3B usually complies but sometimes paraphrases (e.g., "I couldn't find any mention of..."). The lenient detector recognizes variant phrasings — and by that measure, refusal accuracy is a clean 5/5. The strict measure is the honest gap: there's an instruction-following ceiling at this model size. A larger model or LoRA fine-tune on refusal exemplars would close it.

**3. Layered refusal works.**
For `refuse-nvda-future-product`, retrieval similarity was 0.589 (well above the 0.25 floor — so the floor *didn't* catch it). The LLM caught it via the prompt. This is the value of belt-and-suspenders refusal: deterministic floor catches obvious OOD; prompt-level refusal catches the subtler "topic looks related but the filing doesn't actually answer it" cases.

### Ablation: `top_k ∈ {3, 5, 8}`

Hit-rate is **identical (100%) at k=3, k=5, and k=8** on this Q&A set. Implication: k=3 is sufficient for these questions and would cut context-window usage by ~40% vs k=8. Default k=5 buys some buffer for harder questions not yet in the eval. The fact that hit-rate doesn't grow with k is itself a signal — it means the metadata filtering and embedding quality are doing the work, and over-retrieving doesn't add hits, just noise.

---

## Limitations & next steps

Grounded in what the eval actually showed:

1. **Numerical tables in financial statements are the weak link.** The one in-filing eval failure (`msft-total-revenue`) chose a wrong number with high retrieval similarity, confirming that vector embeddings poorly preserve table structure. Next steps: hybrid keyword + vector retrieval; structured table extraction at ingest (parse the income statement once and store rows as `{metric, period, value}` records); a larger generation model for tabular Q&A.
2. **Instruction-following ceiling on a 3B model.** The eval showed 1/5 refusal cases used paraphrased wording instead of the exact canonical string the prompt demanded. Fix paths: a larger model (Llama 3.2 7B / Qwen 2.5 7B if RAM allows); a small LoRA fine-tune on refusal-format exemplars; or accept the variation and design the consumer (UI / API client) to tolerate phrasing variants — which is what the `refused_lenient` detector does today.
3. **Single-filing scope.** Every question is `(ticker, year)`-scoped. Multi-document reasoning ("compare Apple's 2022 and 2023 supply chain language") would require either fan-out retrieval or a different orchestration pattern.
4. **Eval set is small (20 cases).** A larger, stratified set with LLM-as-judge grading would give tighter confidence intervals. The current set is large enough to surface the two systematic failure modes above, which is the point at this stage.
5. **No fine-tuning.** RAG was the right choice for the knowledge dimension (see §6 in the project plan), but a small instruction-tune on output *format* — strict citation syntax, refusal phrasing — would be a defensible next step.
6. **Single-process vector store (Chroma).** Production deployment would move to Weaviate (already in `docker-compose.yml`) for concurrent writes during ingestion and HTTP-only access. Code is already abstracted so the swap is a config change.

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
├── filinglens/ui.py         ← Streamlit chat UI (`streamlit run filinglens/ui.py`)
├── notebooks/eval.ipynb     ← evaluation notebook with embedded results
├── data/
│   ├── eval/                ← Q&A set + results + summary metrics
│   ├── raw/                 ← downloaded 10-K HTML (gitignored)
│   └── chroma/              ← local vector store (gitignored)
└── tests/
```

---

## License

MIT (planned). See `LICENSE` once added.
