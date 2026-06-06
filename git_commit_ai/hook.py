"""Git hook installation and management."""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

from loguru import logger

HOOK_NAME = "prepare-commit-msg"
HOOK_SCRIPT = """#!/bin/sh
# Git Commit AI — auto-generate Conventional Commits via LLM
# Installed by: git-commit-ai install

COMMIT_MSG_FILE="$1"
COMMIT_SOURCE="$2"

# Skip for merge, squash, and amend-with-message flows
case "$COMMIT_SOURCE" in
  merge|squash|commit|template)
    exit 0
    ;;
esac

exec git-commit-ai run "$COMMIT_MSG_FILE"
"""


def _find_git_dir(start: Path | None = None) -> Path | None:
    """Locate the ``.git`` directory from a starting path.

    Args:
        start: Directory to search from. Defaults to cwd.

    Returns:
        Path to ``.git`` directory, or ``None`` if not in a repo.
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
            check=False,
            cwd=start or Path.cwd(),
        )
    except (subprocess.SubprocessError, OSError) as exc:
        logger.warning("Could not locate git directory: {}", exc)
        return None

    if result.returncode != 0:
        return None

    git_dir = Path(result.stdout.strip())
    if not git_dir.is_absolute():
        git_dir = (start or Path.cwd()) / git_dir
    return git_dir.resolve()


def _hooks_dir(global_install: bool = False) -> Path | None:
    """Return the hooks directory for local or global install.

    Args:
        global_install: If True, use global Git template hooks path.

    Returns:
        Path to hooks directory, or ``None`` on failure.
    """
    if global_install:
        try:
            result = subprocess.run(
                ["git", "config", "--global", "init.templateDir"],
                capture_output=True,
                text=True,
                check=False,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            logger.warning("Could not read global template dir: {}", exc)
            return None

        if result.returncode == 0 and result.stdout.strip():
            template = Path(result.stdout.strip())
        else:
            template = Path.home() / ".git-template"
            template.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["git", "config", "--global", "init.templateDir", str(template)],
                check=False,
            )

        hooks = template / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        return hooks

    git_dir = _find_git_dir()
    if git_dir is None:
        return None
    hooks = git_dir / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    return hooks


def install_hook(global_install: bool = False) -> bool:
    """Install the prepare-commit-msg hook.

    Args:
        global_install: Install into global Git template for new repos.

    Returns:
        True if installation succeeded.
    """
    hooks_dir = _hooks_dir(global_install=global_install)
    if hooks_dir is None:
        logger.error("Not inside a Git repository and --global not usable")
        return False

    hook_path = hooks_dir / HOOK_NAME

    if hook_path.exists():
        existing = hook_path.read_text(encoding="utf-8")
        if "git-commit-ai" in existing:
            logger.info("Hook already installed at {}", hook_path)
            return True
        logger.warning("Existing hook at {} — backing up to .bak", hook_path)
        hook_path.rename(hook_path.with_suffix(".bak"))

    hook_path.write_text(HOOK_SCRIPT, encoding="utf-8", newline="\n")

    if sys.platform != "win32":
        hook_path.chmod(hook_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP)

    logger.info("Installed {} at {}", HOOK_NAME, hook_path)
    return True


def uninstall_hook(global_install: bool = False) -> bool:
    """Remove the Git Commit AI hook.

    Args:
        global_install: Remove from global template hooks.

    Returns:
        True if uninstall succeeded or hook was not present.
    """
    hooks_dir = _hooks_dir(global_install=global_install)
    if hooks_dir is None:
        return False

    hook_path = hooks_dir / HOOK_NAME
    if not hook_path.exists():
        logger.info("No hook found at {}", hook_path)
        return True

    content = hook_path.read_text(encoding="utf-8")
    if "git-commit-ai" not in content:
        logger.warning("Hook at {} was not installed by git-commit-ai", hook_path)
        return False

    hook_path.unlink()
    backup = hook_path.with_suffix(".bak")
    if backup.exists():
        backup.rename(hook_path)
        logger.info("Restored previous hook from backup")

    logger.info("Uninstalled hook from {}", hook_path)
    return True
