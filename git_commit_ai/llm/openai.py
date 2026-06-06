"""OpenAI LLM provider."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import openai
from loguru import logger
from openai import APIConnectionError, APIStatusError

from git_commit_ai.config import get_api_key
from git_commit_ai.llm.base import LLMProvider
from git_commit_ai.llm.context_helpers import (
    context_int,
    context_language,
    files_changed_str,
)

if TYPE_CHECKING:
    from git_commit_ai.config import GitCommitAIConfig

DEFAULT_MODEL = "gpt-4o-mini"
MAX_RETRIES = 2
MAX_TOKENS = 150
TEMPERATURE = 0.2

_SYSTEM_PROMPT = """You are a Git commit message generator.
Output exactly ONE Conventional Commit message — no markdown, no quotes, no explanation.

Format: <type>[optional scope][optional !]: <description>

Valid types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert

Rules:
- Subject line max 72 characters
- Use imperative mood
- Lowercase subject
- Be specific
- No period at end of subject
- Output only the commit message"""


class OpenAIProvider(LLMProvider):
    """Generate commit messages using the OpenAI Chat Completions API."""

    def __init__(self, config: GitCommitAIConfig) -> None:
        """Initialize the provider.

        Args:
            config: Application configuration.
        """
        self._config = config
        self._model = config.llm.model or DEFAULT_MODEL
        api_key = get_api_key(config, "OPENAI_API_KEY")
        self._client = openai.OpenAI(api_key=api_key or None)

    def generate(self, diff: str, context: dict[str, object]) -> str | None:
        """Generate a commit message via OpenAI.

        Args:
            diff: Truncated unified diff.
            context: Metadata dict.

        Returns:
            Generated message string, or ``None`` on failure.
        """
        if not get_api_key(self._config, "OPENAI_API_KEY"):
            logger.warning("OpenAI API key not configured")
            return None

        user_content = self._build_user_message(diff, context)

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self._client.chat.completions.create(
                    model=self._model,
                    max_tokens=MAX_TOKENS,
                    temperature=TEMPERATURE,
                    messages=[
                        {"role": "system", "content": _SYSTEM_PROMPT},
                        {"role": "user", "content": user_content},
                    ],
                    timeout=float(self._config.llm.timeout),
                )
                text = response.choices[0].message.content
                if text:
                    return text.strip().splitlines()[0].strip()
                return None
            except (APIConnectionError, APIStatusError) as exc:
                if attempt < MAX_RETRIES:
                    delay = 2**attempt
                    logger.warning(
                        "OpenAI API error (attempt {}): {} — retry in {}s",
                        attempt + 1,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
                else:
                    logger.warning("OpenAI API failed after retries: {}", exc)
            except Exception as exc:
                logger.warning("Unexpected OpenAI error: {}", exc)
                return None

        return None

    @staticmethod
    def _build_user_message(diff: str, context: dict[str, object]) -> str:
        language = context_language(context)
        lang_note = "Write the commit message in French.\n" if language == "fr" else ""
        files_str = files_changed_str(context)
        insertions = context_int(context, "insertions")
        deletions = context_int(context, "deletions")
        return (
            f"{lang_note}"
            f"Files changed: {files_str}\n"
            f"Insertions: {insertions}, Deletions: {deletions}\n\n"
            f"Diff:\n```\n{diff}\n```"
        )
