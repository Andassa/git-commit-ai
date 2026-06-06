"""Tests for Ollama provider and health checks."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from git_commit_ai.config import GitCommitAIConfig
from git_commit_ai.llm.ollama import (
    OllamaProvider,
    get_ollama_base_url,
    is_model_available,
    is_ollama_available,
    list_ollama_models,
    ollama_setup_hint,
)


class TestGetOllamaBaseUrl:
    """Tests for get_ollama_base_url."""

    def test_defaults_to_localhost(self, sample_config: GitCommitAIConfig) -> None:
        assert get_ollama_base_url(sample_config) == "http://localhost:11434"

    def test_uses_config_base_url(self, sample_config: GitCommitAIConfig) -> None:
        sample_config.llm.base_url = "http://127.0.0.1:11435"
        assert get_ollama_base_url(sample_config) == "http://127.0.0.1:11435"

    def test_uses_ollama_host_env(
        self, sample_config: GitCommitAIConfig, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OLLAMA_HOST", "http://ollama.local:11434")
        assert get_ollama_base_url(sample_config) == "http://ollama.local:11434"


class TestOllamaAvailability:
    """Tests for Ollama health checks."""

    def test_is_ollama_available_on_success(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        with patch("git_commit_ai.llm.ollama.requests.get", return_value=mock_response):
            assert is_ollama_available(base_url="http://localhost:11434") is True

    def test_is_ollama_available_on_connection_error(self) -> None:
        with patch(
            "git_commit_ai.llm.ollama.requests.get",
            side_effect=requests.ConnectionError("refused"),
        ):
            assert is_ollama_available(base_url="http://localhost:11434") is False

    def test_list_ollama_models(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [{"name": "llama3.2:latest"}, {"name": "mistral:latest"}]
        }
        with patch("git_commit_ai.llm.ollama.requests.get", return_value=mock_response):
            models = list_ollama_models("http://localhost:11434")
        assert "llama3.2:latest" in models

    def test_is_model_available(self) -> None:
        with patch(
            "git_commit_ai.llm.ollama.list_ollama_models",
            return_value=["llama3.2:latest"],
        ):
            assert is_model_available("http://localhost:11434", "llama3.2") is True
            assert is_model_available("http://localhost:11434", "missing") is False


class TestOllamaSetupHint:
    """Tests for setup hints."""

    def test_hint_when_server_down(self, sample_config: GitCommitAIConfig) -> None:
        with patch("git_commit_ai.llm.ollama.is_ollama_available", return_value=False):
            hint = ollama_setup_hint(sample_config)
        assert "ollama pull llama3.2" in hint

    def test_hint_when_model_missing(self, sample_config: GitCommitAIConfig) -> None:
        with (
            patch("git_commit_ai.llm.ollama.is_ollama_available", return_value=True),
            patch("git_commit_ai.llm.ollama.is_model_available", return_value=False),
        ):
            hint = ollama_setup_hint(sample_config)
        assert hint == "Run: ollama pull llama3.2"


class TestOllamaProvider:
    """Tests for OllamaProvider.generate."""

    def test_returns_none_when_server_down(
        self, sample_config: GitCommitAIConfig
    ) -> None:
        provider = OllamaProvider(sample_config)
        with patch("git_commit_ai.llm.ollama.is_ollama_available", return_value=False):
            assert provider.generate("diff", {}) is None

    def test_generate_success(self, sample_config: GitCommitAIConfig) -> None:
        provider = OllamaProvider(sample_config)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "message": {"content": "feat: add login endpoint"}
        }

        with (
            patch("git_commit_ai.llm.ollama.is_ollama_available", return_value=True),
            patch("git_commit_ai.llm.ollama.is_model_available", return_value=True),
            patch("git_commit_ai.llm.ollama.requests.post", return_value=mock_response),
        ):
            result = provider.generate("diff", {"files_changed": ["auth.py"]})

        assert result == "feat: add login endpoint"
