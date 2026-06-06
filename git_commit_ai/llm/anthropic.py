"""Anthropic Claude LLM provider."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import anthropic
from anthropic import APIConnectionError, APIStatusError
from anthropic.types import TextBlock
from loguru import logger

from git_commit_ai.config import get_api_key
from git_commit_ai.llm.base import LLMProvider
from git_commit_ai.llm.context_helpers import (
    context_int,
    context_language,
    files_changed_str,
)

if TYPE_CHECKING:
    from git_commit_ai.config import GitCommitAIConfig

DEFAULT_MODEL = "claude-sonnet-4-20250514"
MAX_RETRIES = 2
MAX_TOKENS = 150
TEMPERATURE = 0.2

_SYSTEM_PROMPT = """You are a Git commit message generator.
Output exactly ONE Conventional Commit message — no markdown, no quotes, no explanation.

Format: <type>[optional scope][optional !]: <description>

Valid types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert

Rules:
- Subject line max 72 characters
- Use imperative mood ("add" not "added")
- Lowercase subject (except proper nouns)
- Be specific about WHAT changed and WHY when inferable
- No period at end of subject
- Output only the commit message, nothing else"""


class AnthropicProvider(LLMProvider):
    """Generate commit messages using the Anthropic Messages API."""

    def __init__(self, config: GitCommitAIConfig) -> None:
        """Initialize the provider.

        Args:
            config: Application configuration with model and API key settings.
        """
        self._config = config
        self._model = config.llm.model or DEFAULT_MODEL
        api_key = get_api_key(config, "ANTHROPIC_API_KEY")
        self._client = anthropic.Anthropic(api_key=api_key or None)

    def generate(self, diff: str, context: dict[str, object]) -> str | None:
        """Generate a commit message via Claude.

        Args:
            diff: Truncated unified diff.
            context: Metadata dict with files_changed, insertions, deletions, language.

        Returns:
            Generated message string, or ``None`` after retries are exhausted.
        """
        if not get_api_key(self._config, "ANTHROPIC_API_KEY"):
            logger.warning("Anthropic API key not configured")
            return None

        user_content = self._build_user_message(diff, context)
        last_error: Exception | None = None

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self._client.messages.create(
                    model=self._model,
                    max_tokens=MAX_TOKENS,
                    temperature=TEMPERATURE,
                    system=_SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_content}],
                    timeout=float(self._config.llm.timeout),
                )
                text_block = next(
                    (
                        block
                        for block in response.content
                        if isinstance(block, TextBlock)
                    ),
                    None,
                )
                if text_block is None:
                    return None
                text = text_block.text.strip()
                return text.splitlines()[0].strip() if text else None
            except (APIConnectionError, APIStatusError) as exc:
                last_error = exc
                if attempt < MAX_RETRIES:
                    delay = 2**attempt
                    logger.warning(
                        "Anthropic API error (attempt {}): {} — retry in {}s",
                        attempt + 1,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
                else:
                    logger.warning("Anthropic API failed after retries: {}", exc)
            except Exception as exc:
                logger.warning("Unexpected Anthropic error: {}", exc)
                return None

        if last_error:
            logger.debug("Final Anthropic error: {}", last_error)
        return None

    @staticmethod
    def _build_user_message(diff: str, context: dict[str, object]) -> str:
        language = context_language(context)
        lang_note = ""
        if language == "fr":
            lang_note = "Write the commit message in French.\n"

        files_str = files_changed_str(context)
        insertions = context_int(context, "insertions")
        deletions = context_int(context, "deletions")
        return (
            f"{lang_note}"
            f"Files changed: {files_str}\n"
            f"Insertions: {insertions}, Deletions: {deletions}\n\n"
            f"Diff:\n```\n{diff}\n```"
        )
