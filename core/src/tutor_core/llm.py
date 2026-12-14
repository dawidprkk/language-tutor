"""A small interface for LLM providers, so they can be swapped."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMConfig:
    """Provider settings. The model name comes from config, not code."""

    model: str


class LLMProvider(Protocol):
    """Anything that can turn a prompt into a text reply."""

    def complete(self, prompt: str) -> str: ...
