"""Helpers for building LLM prompts from diff context."""

from __future__ import annotations


def files_changed_str(context: dict[str, object]) -> str:
    """Format changed file paths from context metadata."""
    raw = context.get("files_changed", [])
    if isinstance(raw, list):
        names = [str(path) for path in raw]
        return ", ".join(names) if names else "unknown"
    return "unknown"


def context_int(context: dict[str, object], key: str, default: int = 0) -> int:
    """Read an integer value from context with a safe fallback."""
    value = context.get(key, default)
    if isinstance(value, int):
        return value
    return default


def context_language(context: dict[str, object]) -> str:
    """Read language code from context."""
    value = context.get("language", "en")
    return str(value) if value else "en"
