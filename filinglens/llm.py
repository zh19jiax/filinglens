"""LLM provider abstraction.

Today only Ollama is wired up. Adding another provider (Anthropic, OpenAI,
HF Inference API, watsonx) is one new class and one branch in `make_llm`.
The pipeline depends on the abstract `Llm` protocol, not any specific
implementation, so swapping is config-only.
"""

from __future__ import annotations

from typing import Protocol

import ollama


class Llm(Protocol):
    def chat(
        self,
        messages: list[dict],
        *,
        temperature: float = 0.0,
        max_tokens: int = 800,
    ) -> str: ...


class OllamaLlm:
    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        self.model = model
        self._client = ollama.Client(host=base_url)

    def chat(
        self,
        messages: list[dict],
        *,
        temperature: float = 0.0,
        max_tokens: int = 800,
    ) -> str:
        response = self._client.chat(
            model=self.model,
            messages=messages,
            options={"temperature": temperature, "num_predict": max_tokens},
        )
        return response["message"]["content"]


def make_llm(provider: str, model: str, ollama_url: str) -> Llm:
    if provider == "ollama":
        return OllamaLlm(model, ollama_url)
    raise ValueError(
        f"Unsupported LLM provider {provider!r}. "
        f"Add a branch in filinglens.llm.make_llm to support more."
    )
