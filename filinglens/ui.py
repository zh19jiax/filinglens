"""FilingLens Streamlit chat UI.

Run locally:
    streamlit run filinglens/ui.py

Or via the helper script:
    .venv/bin/streamlit run filinglens/ui.py

The UI is a thin presentation layer over `Engine.answer_one`. All retrieval,
generation, refusal, and citation logic lives in the pipeline modules — the
UI just renders.
"""

from __future__ import annotations

import streamlit as st

from filinglens.engine import Engine


@st.cache_resource(
    show_spinner="Loading FilingLens engine (embedder + Chroma + Ollama)..."
)
def get_engine() -> Engine:
    return Engine()


def render_answer(result: dict, ticker: str, year: int) -> None:
    if result["refused"]:
        st.warning(
            f"**{result['answer']}**  \n"
            f"_Top similarity {result['top_similarity']:.3f} — "
            f"the system refused to answer rather than guess._"
        )
        return

    st.markdown(result["answer"])
    st.caption(
        f"Top similarity: {result['top_similarity']:.3f}  ·  "
        f"{len(result['sources'])} source chunk(s)  ·  "
        f"{ticker} FY{year} 10-K"
    )
    with st.expander(f"Sources ({len(result['sources'])})", expanded=False):
        for i, src in enumerate(result["sources"], 1):
            st.markdown(
                f"**#{i} — {src['section']} ({src['section_label']})**  "
                f"·  similarity {src['similarity']:.3f}"
            )
            st.markdown(f"[Open on SEC EDGAR]({src['source_url']})")
            st.text(src["snippet"])
            if i < len(result["sources"]):
                st.divider()


def main() -> None:
    st.set_page_config(page_title="FilingLens", layout="wide")
    st.title("FilingLens")
    st.caption("Plain-English Q&A over SEC 10-K filings, with cited sources.")

    engine = get_engine()

    with st.sidebar:
        st.subheader("Filing")
        ticker = st.selectbox("Company", ["AAPL", "MSFT", "NVDA"])
        year = st.selectbox("Fiscal year", [2023])

        if st.button("Clear chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()

        with st.expander("System info"):
            st.write(f"**LLM:** `{engine.cfg.llm_model}`")
            st.write(
                f"**Embeddings:** `{engine.cfg.embedding_model.split('/')[-1]}`"
            )
            st.write(
                f"**Vector store:** `{engine.cfg.vector_store}` "
                f"({engine.store.count()} chunks total)"
            )
            st.write(f"**Top-k:** {engine.cfg.top_k}")
            st.write(f"**Similarity floor:** {engine.cfg.similarity_floor}")

        st.divider()
        st.markdown("**Sample questions:**")
        samples = [
            "What are the main supply chain risks?",
            "What were total revenues for fiscal year 2023?",
            "Who are the main competitors disclosed?",
            "What customer concentration risks are disclosed?",
        ]
        for q in samples:
            if st.button(q, key=f"sample-{q}", use_container_width=True):
                st.session_state["pending_question"] = q
                st.rerun()

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            if m["role"] == "user":
                st.markdown(m["content"])
            else:
                render_answer(m["content"], m["ticker"], m["year"])

    prompt = st.chat_input(f"Ask about {ticker} FY{year}...")
    pending = st.session_state.pop("pending_question", None)
    if pending:
        prompt = pending

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner(
                f"Retrieving from {ticker} FY{year} 10-K and generating..."
            ):
                try:
                    result = engine.answer_one(ticker, year, prompt)
                except Exception as e:
                    st.error(f"Pipeline error: {e}")
                    st.stop()
            render_answer(result, ticker, year)
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": result,
                "ticker": ticker,
                "year": year,
            }
        )


main()
