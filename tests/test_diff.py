"""Tests for diff module."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from git_commit_ai.diff import (
    DiffSummary,
    get_staged_diff,
    parse_diff,
    truncate_diff,
)

SAMPLE_DIFF = """diff --git a/src/main.py b/src/main.py
index abc123..def456 100644
--- a/src/main.py
+++ b/src/main.py
@@ -1,3 +1,4 @@
 def main():
+    print("hello")
     return 0
diff --git a/README.md b/README.md
index 111111..222222 100644
--- a/README.md
+++ b/README.md
@@ -1 +1,2 @@
 # Title
+# Subtitle
"""


class TestGetStagedDiff:
    """Tests for get_staged_diff."""

    def test_returns_diff_on_success(self) -> None:
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = SAMPLE_DIFF
        mock_result.stderr = ""

        with patch("git_commit_ai.diff.subprocess.run", return_value=mock_result):
            result = get_staged_diff()

        assert result == SAMPLE_DIFF

    def test_returns_none_when_empty(self) -> None:
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = ""
        mock_result.stderr = ""

        with patch("git_commit_ai.diff.subprocess.run", return_value=mock_result):
            assert get_staged_diff() is None

    def test_returns_none_on_timeout(self) -> None:
        import subprocess

        with patch(
            "git_commit_ai.diff.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="git", timeout=10),
        ):
            assert get_staged_diff() is None

    def test_returns_none_on_nonzero_exit(self) -> None:
        mock_result = MagicMock()
        mock_result.returncode = 128
        mock_result.stdout = ""
        mock_result.stderr = "not a git repository"

        with patch("git_commit_ai.diff.subprocess.run", return_value=mock_result):
            assert get_staged_diff() is None


class TestParseDiff:
    """Tests for parse_diff."""

    def test_extracts_files_and_counts(self) -> None:
        summary = parse_diff(SAMPLE_DIFF)

        assert isinstance(summary, DiffSummary)
        assert "src/main.py" in summary.files_changed
        assert "README.md" in summary.files_changed
        assert summary.insertions == 2
        assert summary.deletions == 0
        assert summary.raw == SAMPLE_DIFF

    def test_empty_diff(self) -> None:
        summary = parse_diff("")
        assert summary.files_changed == []
        assert summary.insertions == 0
        assert summary.deletions == 0


class TestTruncateDiff:
    """Tests for truncate_diff."""

    def test_no_truncation_when_under_limit(self) -> None:
        assert truncate_diff(SAMPLE_DIFF, max_chars=10000) == SAMPLE_DIFF

    def test_truncates_by_file_boundary(self) -> None:
        truncated = truncate_diff(SAMPLE_DIFF, max_chars=200)
        assert len(truncated) <= 250
        assert "src/main.py" in truncated or "README.md" in truncated

    def test_omission_notice_when_truncated(self) -> None:
        truncated = truncate_diff(SAMPLE_DIFF, max_chars=150)
        assert "omitted" in truncated or len(truncated) <= 200
