"""Tests for Git hook installation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from git_commit_ai.hook import HOOK_NAME, HOOK_SCRIPT, install_hook, uninstall_hook


class TestInstallHook:
    """Tests for install_hook."""

    def test_installs_hook_in_repo(self, tmp_path: Path) -> None:
        hooks_dir = tmp_path / ".git" / "hooks"
        hooks_dir.mkdir(parents=True)

        with patch("git_commit_ai.hook._hooks_dir", return_value=hooks_dir):
            assert install_hook() is True

        hook_path = hooks_dir / HOOK_NAME
        assert hook_path.exists()
        assert "git-commit-ai" in hook_path.read_text(encoding="utf-8")
        assert hook_path.read_text(encoding="utf-8") == HOOK_SCRIPT

    def test_idempotent_when_already_installed(self, tmp_path: Path) -> None:
        hooks_dir = tmp_path / ".git" / "hooks"
        hooks_dir.mkdir(parents=True)
        hook_path = hooks_dir / HOOK_NAME
        hook_path.write_text(HOOK_SCRIPT, encoding="utf-8")

        with patch("git_commit_ai.hook._hooks_dir", return_value=hooks_dir):
            assert install_hook() is True

        assert hook_path.read_text(encoding="utf-8") == HOOK_SCRIPT

    def test_fails_outside_repo(self) -> None:
        with patch("git_commit_ai.hook._hooks_dir", return_value=None):
            assert install_hook() is False


class TestUninstallHook:
    """Tests for uninstall_hook."""

    def test_removes_installed_hook(self, tmp_path: Path) -> None:
        hooks_dir = tmp_path / ".git" / "hooks"
        hooks_dir.mkdir(parents=True)
        hook_path = hooks_dir / HOOK_NAME
        hook_path.write_text(HOOK_SCRIPT, encoding="utf-8")

        with patch("git_commit_ai.hook._hooks_dir", return_value=hooks_dir):
            assert uninstall_hook() is True

        assert not hook_path.exists()

    def test_restores_backup(self, tmp_path: Path) -> None:
        hooks_dir = tmp_path / ".git" / "hooks"
        hooks_dir.mkdir(parents=True)
        hook_path = hooks_dir / HOOK_NAME
        backup = hooks_dir / f"{HOOK_NAME}.bak"
        backup.write_text("# old hook\n", encoding="utf-8")
        hook_path.write_text(HOOK_SCRIPT, encoding="utf-8")

        with patch("git_commit_ai.hook._hooks_dir", return_value=hooks_dir):
            assert uninstall_hook() is True

        assert hook_path.read_text(encoding="utf-8") == "# old hook\n"

    def test_refuses_foreign_hook(self, tmp_path: Path) -> None:
        hooks_dir = tmp_path / ".git" / "hooks"
        hooks_dir.mkdir(parents=True)
        hook_path = hooks_dir / HOOK_NAME
        hook_path.write_text("# custom hook\n", encoding="utf-8")

        with patch("git_commit_ai.hook._hooks_dir", return_value=hooks_dir):
            assert uninstall_hook() is False
