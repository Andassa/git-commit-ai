"""Tests for CLI commands."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from git_commit_ai.cli import (
    EXIT_SKIP,
    EXIT_SUCCESS,
    _generate_message,
    _run_hook,
    main,
)
from git_commit_ai.config import GitCommitAIConfig, load_config


@pytest.fixture
def runner() -> CliRunner:
    """Click CLI test runner."""
    return CliRunner()


class TestCliConfig:
    """Tests for config command."""

    def test_config_show(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["config"])
        assert result.exit_code == 0
        assert "llm.provider" in result.output

    def test_config_set(
        self, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        config_path = tmp_path / ".gitcommitai.toml"
        monkeypatch.setattr("git_commit_ai.cli.DEFAULT_CONFIG_PATH", config_path)

        result = runner.invoke(main, ["config", "--set", "llm.provider=ollama"])
        assert result.exit_code == 0
        assert config_path.is_file()
        content = config_path.read_text(encoding="utf-8")
        assert "ollama" in content


class TestGenerateMessage:
    """Tests for _generate_message orchestration."""

    def test_returns_none_without_staged_diff(
        self, sample_config: GitCommitAIConfig
    ) -> None:
        with patch("git_commit_ai.cli.get_staged_diff", return_value=None):
            assert _generate_message(sample_config) is None

    def test_formats_valid_llm_output(self, sample_config: GitCommitAIConfig) -> None:
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "feat(auth): add oauth login"

        with (
            patch(
                "git_commit_ai.cli.get_staged_diff", return_value="diff --git a/x b/x"
            ),
            patch(
                "git_commit_ai.cli._get_provider",
                return_value=mock_provider,
            ),
        ):
            result = _generate_message(sample_config)

        assert result == "feat(auth): add oauth login"


class TestRunHook:
    """Tests for _run_hook."""

    def test_auto_accept_writes_message(
        self,
        commit_msg_file: Path,
        sample_config: GitCommitAIConfig,
    ) -> None:
        sample_config.behavior.auto_accept = True

        with (
            patch(
                "git_commit_ai.cli.get_staged_diff", return_value="diff --git a/x b/x"
            ),
            patch(
                "git_commit_ai.cli._generate_message",
                return_value="feat: add feature",
            ),
        ):
            code = _run_hook(str(commit_msg_file), sample_config)

        assert code == EXIT_SUCCESS
        assert "feat: add feature" in commit_msg_file.read_text(encoding="utf-8")

    def test_skip_returns_exit_code_2(
        self,
        commit_msg_file: Path,
        sample_config: GitCommitAIConfig,
    ) -> None:
        with (
            patch(
                "git_commit_ai.cli.get_staged_diff", return_value="diff --git a/x b/x"
            ),
            patch(
                "git_commit_ai.cli._generate_message",
                return_value="feat: add feature",
            ),
            patch("git_commit_ai.cli.sys.stdout.isatty", return_value=True),
            patch("git_commit_ai.cli.prompt_user", return_value=None),
        ):
            code = _run_hook(str(commit_msg_file), sample_config)

        assert code == EXIT_SKIP

    def test_preserves_existing_message(
        self,
        tmp_path: Path,
        sample_config: GitCommitAIConfig,
    ) -> None:
        msg_file = tmp_path / "COMMIT_EDITMSG"
        msg_file.write_text("fix: manual message\n", encoding="utf-8")

        with patch("git_commit_ai.cli._generate_message") as mock_gen:
            code = _run_hook(str(msg_file), sample_config)

        assert code == EXIT_SUCCESS
        mock_gen.assert_not_called()


class TestLoadConfigIntegration:
    """Smoke test for config loading in CLI context."""

    def test_missing_config_does_not_crash(self, tmp_path: Path) -> None:
        cfg = load_config(tmp_path / "missing.toml")
        assert cfg.llm.provider == "ollama"
