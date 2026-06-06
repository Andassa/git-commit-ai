"""Tests for config module."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from git_commit_ai.config import GitCommitAIConfig, get_api_key, load_config


class TestLoadConfig:
    """Tests for load_config."""

    def test_defaults_when_file_missing(self, tmp_path: Path) -> None:
        missing = tmp_path / "nonexistent.toml"
        config = load_config(missing)

        assert isinstance(config, GitCommitAIConfig)
        assert config.llm.provider == "ollama"
        assert config.llm.model == "llama3.2"
        assert config.format.max_length == 72
        assert config.behavior.fallback_on_error is True

    def test_loads_from_toml(self, tmp_path: Path) -> None:
        config_file = tmp_path / "test.toml"
        config_file.write_text(
            """
[llm]
provider = "ollama"
model = "llama3"
timeout = 30

[format]
language = "fr"
max_length = 80

[behavior]
auto_accept = true
""",
            encoding="utf-8",
        )

        config = load_config(config_file)
        assert config.llm.provider == "ollama"
        assert config.llm.model == "llama3"
        assert config.llm.timeout == 30
        assert config.format.language == "fr"
        assert config.format.max_length == 80
        assert config.behavior.auto_accept is True

    def test_invalid_timeout_rejected_by_validation(self) -> None:
        with pytest.raises(ValidationError):
            GitCommitAIConfig(llm={"timeout": 0})


class TestGetApiKey:
    """Tests for get_api_key."""

    def test_prefers_config_over_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        config = GitCommitAIConfig(llm={"api_key": "from-config"})
        monkeypatch.setenv("ANTHROPIC_API_KEY", "from-env")
        assert get_api_key(config, "ANTHROPIC_API_KEY") == "from-config"

    def test_falls_back_to_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        config = GitCommitAIConfig()
        monkeypatch.setenv("ANTHROPIC_API_KEY", "from-env")
        assert get_api_key(config, "ANTHROPIC_API_KEY") == "from-env"

    def test_empty_when_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        config = GitCommitAIConfig()
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        assert get_api_key(config, "ANTHROPIC_API_KEY") == ""
