"""LangChain RecursiveCharacterTextSplitter wrapper.

The recursive splitter breaks on paragraph boundaries first, then sentence,
then word, falling back to character split only as a last resort. So chunks
rarely break mid-sentence, which materially improves retrieval quality —
each chunk is a coherent piece of text the embedding model can represent
faithfully.
"""

from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_text(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_text(text)
