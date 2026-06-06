"""Conventional Commits parsing, validation, and formatting."""

from __future__ import annotations

import re
from dataclasses import dataclass

VALID_TYPES = frozenset(
    {
        "feat",
        "fix",
        "docs",
        "style",
        "refactor",
        "perf",
        "test",
        "build",
        "ci",
        "chore",
        "revert",
    }
)

_HEADER_PATTERN = re.compile(
    r"^(?P<type>[a-z]+)"
    r"(?:\((?P<scope>[^)]+)\))?"
    r"(?P<breaking>!)?: "
    r"(?P<description>.+)$"
)


@dataclass
class CommitMessage:
    """Structured representation of a Conventional Commit message."""

    type: str
    scope: str | None
    breaking: bool
    description: str
    body: str | None


def parse_message(raw: str) -> CommitMessage | None:
    """Parse a raw commit message into structured form.

    Args:
        raw: Full commit message string (header + optional body).

    Returns:
        Parsed message, or ``None`` if the format is invalid.
    """
    text = raw.strip()
    if not text:
        return None

    lines = text.splitlines()
    header = lines[0].strip()
    match = _HEADER_PATTERN.match(header)
    if not match:
        return None

    commit_type = match.group("type")
    if commit_type not in VALID_TYPES:
        return None

    description = match.group("description").strip()
    if not description:
        return None

    body: str | None = None
    if len(lines) > 1:
        body_lines = lines[1:]
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
        if body_lines:
            body = "\n".join(body_lines).strip() or None

    return CommitMessage(
        type=commit_type,
        scope=match.group("scope"),
        breaking=match.group("breaking") == "!",
        description=description,
        body=body,
    )


def validate(msg: CommitMessage, max_len: int = 72) -> list[str]:
    """Return a list of validation violations for a commit message.

    Args:
        msg: Structured commit message.
        max_len: Maximum allowed length for the subject line.

    Returns:
        List of human-readable violation messages (empty if valid).
    """
    violations: list[str] = []

    if msg.type not in VALID_TYPES:
        violations.append(f"Invalid type: {msg.type!r}")

    prefix = msg.type
    if msg.scope:
        prefix = f"{msg.type}({msg.scope})"
    if msg.breaking:
        prefix = f"{prefix}!"

    full_subject = f"{prefix}: {msg.description}"
    if len(full_subject) > max_len:
        violations.append(
            f"Subject line too long ({len(full_subject)} > {max_len} chars)"
        )

    if msg.description.endswith("."):
        violations.append("Subject line should not end with a period")

    return violations


def format_message(msg: CommitMessage) -> str:
    """Reconstruct a commit message string from structured form.

    Args:
        msg: Structured commit message.

    Returns:
        Formatted commit message ready for Git.
    """
    prefix = msg.type
    if msg.scope:
        prefix = f"{msg.type}({msg.scope})"
    if msg.breaking:
        prefix = f"{prefix}!"

    header = f"{prefix}: {msg.description}"
    if msg.body:
        return f"{header}\n\n{msg.body}"
    return header
