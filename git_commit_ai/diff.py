"""Staged diff retrieval and parsing for Git Commit AI."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass

from loguru import logger

GIT_DIFF_TIMEOUT_SECONDS = 10


@dataclass
class DiffSummary:
    """Metadata extracted from a unified diff."""

    files_changed: list[str]
    insertions: int
    deletions: int
    raw: str


def get_staged_diff() -> str | None:
    """Return the staged diff via ``git diff --staged``.

    Returns:
        Unified diff string, or ``None`` if empty or on recoverable error.
    """
    try:
        result = subprocess.run(
            ["git", "diff", "--staged", "--unified=3"],
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_DIFF_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        logger.warning(
            "git diff timed out after {}s: {}", GIT_DIFF_TIMEOUT_SECONDS, exc
        )
        return None
    except subprocess.CalledProcessError as exc:
        logger.warning("git diff failed: {}", exc)
        return None

    if result.returncode != 0:
        stderr = result.stderr.strip()
        if stderr:
            logger.warning("git diff returned {}: {}", result.returncode, stderr)
        return None

    diff = result.stdout
    if not diff or not diff.strip():
        return None

    return diff


def truncate_diff(diff: str, max_chars: int = 6000) -> str:
    """Truncate a diff intelligently by file boundaries.

    Rather than cutting mid-line, keeps complete ``diff --git`` hunks until
    the character budget is reached.

    Args:
        diff: Full unified diff string.
        max_chars: Maximum number of characters to retain.

    Returns:
        Truncated diff, possibly with a summary suffix if truncated.
    """
    if len(diff) <= max_chars:
        return diff

    file_pattern = re.compile(r"(?=^diff --git )", re.MULTILINE)
    parts = file_pattern.split(diff)
    header = parts[0] if parts and not parts[0].startswith("diff --git") else ""
    file_chunks = [p for p in parts if p.startswith("diff --git")]

    kept: list[str] = []
    total = len(header)

    if header:
        kept.append(header.rstrip("\n"))

    for chunk in file_chunks:
        chunk_with_newline = chunk if chunk.endswith("\n") else chunk + "\n"
        if total + len(chunk_with_newline) > max_chars:
            break
        kept.append(chunk_with_newline.rstrip("\n"))
        total += len(chunk_with_newline)

    if not kept and file_chunks:
        kept.append(file_chunks[0][:max_chars])

    truncated_count = len(file_chunks) - sum(
        1 for c in kept if c.startswith("diff --git")
    )
    result = "\n".join(kept).strip()
    if truncated_count > 0:
        result += f"\n\n... [{truncated_count} more file(s) omitted]"
    return result


def parse_diff(diff: str) -> DiffSummary:
    """Extract metadata from a unified diff string.

    Args:
        diff: Unified diff output from Git.

    Returns:
        Summary with file list, insertion/deletion counts, and raw diff.
    """
    files_changed: list[str] = []
    insertions = 0
    deletions = 0

    file_pattern = re.compile(r"^diff --git a/(.+?) b/(.+)$", re.MULTILINE)
    for match in file_pattern.finditer(diff):
        new_path = match.group(2)
        if new_path not in files_changed:
            files_changed.append(new_path)

    for line in diff.splitlines():
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            insertions += 1
        elif line.startswith("-"):
            deletions += 1

    return DiffSummary(
        files_changed=files_changed,
        insertions=insertions,
        deletions=deletions,
        raw=diff,
    )
