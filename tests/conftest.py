"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from git_commit_ai.config import GitCommitAIConfig


@pytest.fixture
def sample_config() -> GitCommitAIConfig:
    """Default configuration with Anthropic provider."""
    return GitCommitAIConfig()


@pytest.fixture
def commit_msg_file(tmp_path: Path) -> Path:
    """Empty COMMIT_EDITMSG file for hook tests."""
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text("# Please enter the commit message\n", encoding="utf-8")
    return path
