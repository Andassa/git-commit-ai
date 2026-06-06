"""Tests for interactive prompt module."""

from __future__ import annotations

from unittest.mock import patch

from git_commit_ai.diff import DiffSummary
from git_commit_ai.interactive import prompt_user


class TestPromptUser:
    """Tests for prompt_user."""

    def test_non_tty_accepts_silently(self) -> None:
        summary = DiffSummary(
            files_changed=["a.py"],
            insertions=5,
            deletions=1,
            raw="",
        )
        with patch("git_commit_ai.interactive.sys.stdout.isatty", return_value=False):
            result = prompt_user("feat: add feature", summary)
        assert result == "feat: add feature"

    def test_tty_accept(self) -> None:
        summary = DiffSummary(files_changed=[], insertions=0, deletions=0, raw="")
        with (
            patch("git_commit_ai.interactive.sys.stdout.isatty", return_value=True),
            patch(
                "git_commit_ai.interactive.Prompt.ask",
                side_effect=["a"],
            ),
            patch("git_commit_ai.interactive.console.print"),
        ):
            result = prompt_user("chore: update deps", summary)
        assert result == "chore: update deps"

    def test_tty_skip_returns_none(self) -> None:
        summary = DiffSummary(files_changed=[], insertions=0, deletions=0, raw="")
        with (
            patch("git_commit_ai.interactive.sys.stdout.isatty", return_value=True),
            patch("git_commit_ai.interactive.Prompt.ask", return_value="s"),
            patch("git_commit_ai.interactive.console.print"),
        ):
            result = prompt_user("feat: skip me", summary)
        assert result is None

    def test_tty_regenerate_signal(self) -> None:
        summary = DiffSummary(files_changed=[], insertions=0, deletions=0, raw="")
        with (
            patch("git_commit_ai.interactive.sys.stdout.isatty", return_value=True),
            patch("git_commit_ai.interactive.Prompt.ask", return_value="r"),
            patch("git_commit_ai.interactive.console.print"),
        ):
            result = prompt_user("feat: retry", summary)
        assert result == "__REGENERATE__"
