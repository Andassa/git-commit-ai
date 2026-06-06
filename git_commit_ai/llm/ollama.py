"""Ollama local LLM provider."""

from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING, Any

import requests
from loguru import logger

from git_commit_ai.llm.base import LLMProvider
from git_commit_ai.llm.context_helpers import context_int, files_changed_str

if TYPE_CHECKING:
    from git_commit_ai.config import GitCommitAIConfig

DEFAULT_MODEL = "llama3.2"
DEFAULT_BASE_URL = "http://localhost:11434"
MAX_RETRIES = 2
HEALTH_CHECK_TIMEOUT = 2.0

_SYSTEM_PROMPT = """You are a Git commit message generator.
Output exactly ONE Conventional Commit message.

Format: <type>[optional scope]: <description>
Valid types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert
Max 72 chars. Imperative mood. No period. Output only the message."""

SETUP_HINT = "Install Ollama from https://ollama.com then run: ollama pull {model}"


def get_ollama_base_url(config: GitCommitAIConfig) -> str:
    """Resolve the Ollama server URL from config or environment.

    Args:
        config: Application configuration.

    Returns:
        Normalized base URL without trailing slash.
    """
    if config.llm.base_url.strip():
        url = config.llm.base_url.strip()
    else:
        url = os.environ.get("OLLAMA_HOST", DEFAULT_BASE_URL)

    if not url.startswith("http"):
        url = f"http://{url}"

    return url.rstrip("/")


def is_ollama_available(
    base_url: str | None = None,
    config: GitCommitAIConfig | None = None,
    timeout: float = HEALTH_CHECK_TIMEOUT,
) -> bool:
    """Check whether an Ollama server responds on the tags endpoint.

    Args:
        base_url: Explicit server URL. If omitted, resolved from config.
        config: Application configuration used when ``base_url`` is omitted.
        timeout: HTTP timeout in seconds.

    Returns:
        True if Ollama responds with HTTP 200.
    """
    if base_url is None:
        if config is None:
            base_url = DEFAULT_BASE_URL
        else:
            base_url = get_ollama_base_url(config)

    try:
        response = requests.get(f"{base_url}/api/tags", timeout=timeout)
        return response.status_code == 200
    except requests.RequestException:
        return False


def list_ollama_models(
    base_url: str,
    timeout: float = HEALTH_CHECK_TIMEOUT,
) -> list[str]:
    """Return model names reported by the local Ollama instance.

    Args:
        base_url: Ollama server URL.
        timeout: HTTP timeout in seconds.

    Returns:
        List of model names, or empty list on failure.
    """
    try:
        response = requests.get(f"{base_url}/api/tags", timeout=timeout)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.debug("Could not list Ollama models: {}", exc)
        return []

    models: list[str] = []
    raw_models = data.get("models", [])
    if not isinstance(raw_models, list):
        return models

    for item in raw_models:
        if isinstance(item, dict):
            name = item.get("name")
            if isinstance(name, str):
                models.append(name)
    return models


def is_model_available(
    base_url: str, model: str, timeout: float = HEALTH_CHECK_TIMEOUT
) -> bool:
    """Check whether a model is present in the local Ollama registry.

    Args:
        base_url: Ollama server URL.
        model: Model name configured for generation.
        timeout: HTTP timeout in seconds.

    Returns:
        True if the model name matches a local tag.
    """
    models = list_ollama_models(base_url, timeout=timeout)
    return any(entry == model or entry.startswith(f"{model}:") for entry in models)


def ollama_setup_hint(config: GitCommitAIConfig) -> str:
    """Return a one-line setup hint for missing Ollama or model.

    Args:
        config: Application configuration.

    Returns:
        Human-readable setup instructions.
    """
    model = config.llm.model or DEFAULT_MODEL
    base_url = get_ollama_base_url(config)

    if not is_ollama_available(base_url=base_url, config=config):
        return SETUP_HINT.format(model=model)

    if not is_model_available(base_url, model):
        return f"Run: ollama pull {model}"

    return ""


class OllamaProvider(LLMProvider):
    """Generate commit messages using a local Ollama instance."""

    def __init__(self, config: GitCommitAIConfig) -> None:
        """Initialize the provider.

        Args:
            config: Application configuration.
        """
        self._config = config
        self._model = config.llm.model or DEFAULT_MODEL
        self._base_url = get_ollama_base_url(config)

    def generate(self, diff: str, context: dict[str, object]) -> str | None:
        """Generate a commit message via Ollama.

        Args:
            diff: Truncated unified diff.
            context: Metadata dict.

        Returns:
            Generated message string, or ``None`` on failure.
        """
        if not is_ollama_available(base_url=self._base_url, config=self._config):
            hint = ollama_setup_hint(self._config)
            logger.warning("Ollama is not running at {}", self._base_url)
            if hint:
                logger.warning(hint)
            return None

        if not is_model_available(self._base_url, self._model):
            hint = ollama_setup_hint(self._config)
            logger.warning("Ollama model {} is not available locally", self._model)
            if hint:
                logger.warning(hint)
            return None

        user_content = self._build_user_message(diff, context)
        url = f"{self._base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": 150},
        }

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = requests.post(
                    url,
                    json=payload,
                    timeout=float(self._config.llm.timeout),
                )
                response.raise_for_status()
                data = response.json()
                message_data = data.get("message", {})
                content = ""
                if isinstance(message_data, dict):
                    raw_content = message_data.get("content", "")
                    content = str(raw_content) if raw_content else ""
                if content:
                    return content.strip().splitlines()[0].strip()
                return None
            except requests.RequestException as exc:
                if attempt < MAX_RETRIES:
                    delay = 2**attempt
                    logger.warning(
                        "Ollama request failed (attempt {}): {} — retry in {}s",
                        attempt + 1,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
                else:
                    logger.warning("Ollama failed after retries: {}", exc)
            except Exception as exc:
                logger.warning("Unexpected Ollama error: {}", exc)
                return None

        return None

    @staticmethod
    def _build_user_message(diff: str, context: dict[str, object]) -> str:
        files_str = files_changed_str(context)
        insertions = context_int(context, "insertions")
        deletions = context_int(context, "deletions")
        return (
            f"Files changed: {files_str}\n"
            f"Insertions: {insertions}, Deletions: {deletions}\n\n"
            f"Diff:\n{diff}"
        )
