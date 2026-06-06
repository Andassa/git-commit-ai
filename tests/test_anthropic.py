"""Tests for Anthropic LLM provider."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from anthropic import APIConnectionError
from anthropic.types import TextBlock

from git_commit_ai.config import GitCommitAIConfig
from git_commit_ai.llm.anthropic import AnthropicProvider


class TestAnthropicProvider:
    """Tests for AnthropicProvider."""

    def test_returns_none_without_api_key(
        self, sample_config: GitCommitAIConfig
    ) -> None:
        provider = AnthropicProvider(sample_config)
        result = provider.generate("diff content", {"files_changed": ["a.py"]})
        assert result is None

    def test_generate_success(
        self,
        sample_config: GitCommitAIConfig,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        sample_config.llm.api_key = "test-key"
        provider = AnthropicProvider(sample_config)

        mock_response = MagicMock()
        mock_response.content = [
            TextBlock(type="text", text="feat: add login endpoint"),
        ]

        with patch.object(
            provider._client.messages,
            "create",
            return_value=mock_response,
        ) as mock_create:
            result = provider.generate(
                "diff",
                {
                    "files_changed": ["auth.py"],
                    "insertions": 10,
                    "deletions": 2,
                    "language": "en",
                },
            )

        assert result == "feat: add login endpoint"
        mock_create.assert_called_once()

    def test_retries_on_connection_error(
        self,
        sample_config: GitCommitAIConfig,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        sample_config.llm.api_key = "test-key"
        provider = AnthropicProvider(sample_config)

        mock_response = MagicMock()
        mock_response.content = [TextBlock(type="text", text="fix: handle timeout")]

        with (
            patch.object(
                provider._client.messages,
                "create",
                side_effect=[
                    APIConnectionError(request=MagicMock()),
                    mock_response,
                ],
            ),
            patch("git_commit_ai.llm.anthropic.time.sleep"),
        ):
            result = provider.generate("diff", {})

        assert result == "fix: handle timeout"

    def test_build_user_message_french(self) -> None:
        message = AnthropicProvider._build_user_message(
            "diff text",
            {
                "files_changed": ["main.py"],
                "insertions": 1,
                "deletions": 0,
                "language": "fr",
            },
        )
        assert "French" in message
        assert "main.py" in message
