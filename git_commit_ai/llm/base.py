"""Abstract base class for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Abstract interface for generating commit messages from diffs."""

    @abstractmethod
    def generate(self, diff: str, context: dict[str, object]) -> str | None:
        """Generate a commit message from a staged diff.

        Args:
            diff: Truncated unified diff string.
            context: Additional metadata (files, insertions, deletions, language).

        Returns:
            Raw commit message string, or ``None`` on failure.
        """
